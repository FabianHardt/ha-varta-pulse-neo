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
from pyvartapulseneo import (
    ModbusClient,
    ModbusData,
    VartaAuthError,
    VartaError,
    WebClient,
    WebData,
)

from .const import DOMAIN, WEB_SCAN_INTERVAL
from .counter import CounterGuard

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
            data = await self.client.read()
        except VartaError as err:
            raise UpdateFailed(str(err)) from err
        return dataclasses.replace(
            data, charged_energy=self._charged.update(data.charged_energy, time.monotonic())
        )


WEB_COUNTERS = (
    "charged_energy",
    "discharged_energy",
    "battery_charged_energy",
    "battery_discharged_energy",
    "grid_import_energy",
    "grid_export_energy",
    "pv_energy",
)


class WebCoordinator(DataUpdateCoordinator[WebData]):
    def __init__(self, hass: HomeAssistant, entry: VartaConfigEntry, client: WebClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} web",
            update_interval=WEB_SCAN_INTERVAL,
        )
        self.client = client
        self._counters = {key: CounterGuard() for key in WEB_COUNTERS}

    async def _async_update_data(self) -> WebData:
        try:
            data = await self.client.read()
        except VartaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except VartaError as err:
            raise UpdateFailed(str(err)) from err
        now = time.monotonic()
        return dataclasses.replace(
            data,
            **{key: guard.update(getattr(data, key), now) for key, guard in self._counters.items()},
        )
