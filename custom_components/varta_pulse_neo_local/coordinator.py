from __future__ import annotations

import dataclasses
import logging
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import WebApiAuthError, WebApiClient, WebApiError
from .const import DOMAIN, WEB_SCAN_INTERVAL
from .counter import CounterGuard
from .modbus import ModbusClient, ModbusData, ModbusError, read_all

_LOGGER = logging.getLogger(__name__)


@dataclass
class VartaRuntimeData:
    modbus: ModbusCoordinator
    web: WebCoordinator | None
    info: dict[str, Any]


type VartaConfigEntry = ConfigEntry[VartaRuntimeData]


class ModbusCoordinator(DataUpdateCoordinator[ModbusData]):
    def __init__(
        self,
        hass: HomeAssistant,
        entry: VartaConfigEntry,
        client: ModbusClient,
        interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} modbus",
            update_interval=timedelta(seconds=interval),
        )
        self.client = client
        self._charged = CounterGuard()

    async def _async_update_data(self) -> ModbusData:
        try:
            data = await read_all(self.client)
        except ModbusError as err:
            raise UpdateFailed(str(err)) from err
        return dataclasses.replace(
            data, charged_energy=self._charged.update(data.charged_energy, time.monotonic())
        )


class WebCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: VartaConfigEntry, client: WebApiClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} web",
            update_interval=WEB_SCAN_INTERVAL,
        )
        self.client = client
        self._counters: dict[str, CounterGuard] = {}

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self.client.data()
            errors = await self.client.errors()
        except WebApiAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except WebApiError as err:
            raise UpdateFailed(str(err)) from err
        self._guard_counters(data)
        return {"data": data, "errors": errors}

    def _guard_counters(self, data: dict[str, Any]) -> None:
        counters = data.get("pulse", {}).get("procImg", {}).get("counters")
        if not isinstance(counters, dict):
            return
        now = time.monotonic()
        for key, raw in counters.items():
            if not key.startswith("energyCounter") or not isinstance(raw, (int, float)):
                continue
            guard = self._counters.setdefault(key, CounterGuard())
            wh = guard.update(raw / 3600, now)
            counters[key] = None if wh is None else wh * 3600
