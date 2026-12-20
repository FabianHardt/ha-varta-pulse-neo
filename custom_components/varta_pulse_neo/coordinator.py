from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import WebApiAuthError, WebApiClient, WebApiError
from .const import DOMAIN, WEB_SCAN_INTERVAL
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

    async def _async_update_data(self) -> ModbusData:
        try:
            return await read_all(self.client)
        except ModbusError as err:
            raise UpdateFailed(str(err)) from err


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

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self.client.data()
            errors = await self.client.errors()
        except WebApiAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except WebApiError as err:
            raise UpdateFailed(str(err)) from err
        return {"data": data, "errors": errors}
