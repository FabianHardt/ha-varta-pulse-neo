from __future__ import annotations

import logging
from dataclasses import dataclass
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

from .const import DOMAIN, MODBUS_SCAN_INTERVAL, WEB_SCAN_INTERVAL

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
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} modbus",
            update_interval=MODBUS_SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> ModbusData:
        try:
            return await self.client.read()
        except VartaError as err:
            raise UpdateFailed(str(err)) from err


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

    async def _async_update_data(self) -> WebData:
        try:
            return await self.client.read()
        except VartaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except VartaError as err:
            raise UpdateFailed(str(err)) from err
