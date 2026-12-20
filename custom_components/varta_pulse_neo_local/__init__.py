"""The VARTA pulse neo integration."""

from __future__ import annotations

import aiohttp
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import WebApiClient, WebApiError
from .const import CONF_UNIT_ID, DEFAULT_SCAN_INTERVAL
from .coordinator import (
    ModbusCoordinator,
    VartaConfigEntry,
    VartaRuntimeData,
    WebCoordinator,
)
from .modbus import ModbusClient

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: VartaConfigEntry) -> bool:
    host = entry.data[CONF_HOST]
    client = ModbusClient(host, entry.data[CONF_PORT], entry.data[CONF_UNIT_ID])
    modbus = ModbusCoordinator(
        hass,
        entry,
        client,
        entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )

    # Own session: the device uses a self-signed certificate and a login cookie.
    web_client = WebApiClient(
        async_create_clientsession(
            hass, verify_ssl=False, cookie_jar=aiohttp.CookieJar(unsafe=True)
        ),
        host,
        entry.data.get(CONF_USERNAME),
        entry.data.get(CONF_PASSWORD),
    )
    try:
        info = await web_client.info()
    except WebApiError:
        info = {}

    web = WebCoordinator(hass, entry, web_client) if web_client.has_credentials else None

    await modbus.async_config_entry_first_refresh()
    if web is not None:
        await web.async_config_entry_first_refresh()

    entry.runtime_data = VartaRuntimeData(modbus=modbus, web=web, info=info)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VartaConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.modbus.client.close()
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: VartaConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
