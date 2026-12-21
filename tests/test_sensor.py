from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pyvartapulseneo import VartaAuthError, VartaConnectionError

from custom_components.varta_pulse_neo_local.const import DOMAIN
from custom_components.varta_pulse_neo_local.diagnostics import (
    async_get_config_entry_diagnostics,
)

DATA = {"host": "192.0.2.10", "port": 502, "unit_id": 1}


def _state(hass, entity_registry, key):
    entity_id = entity_registry.async_get_entity_id("sensor", DOMAIN, f"123456789_{key}")
    assert entity_id, key
    return hass.states.get(entity_id)


async def _setup(hass, data):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="123456789", data=data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_modbus_sensors(hass, entity_registry: er.EntityRegistry, mock_modbus, mock_web):
    await _setup(hass, DATA)
    assert _state(hass, entity_registry, "soc").state == "55"
    assert _state(hass, entity_registry, "battery_power").state == "-1500"
    assert _state(hass, entity_registry, "discharge_power").state == "1500"
    assert _state(hass, entity_registry, "charge_power").state == "0"
    assert _state(hass, entity_registry, "grid_power").state == "-1277"
    assert _state(hass, entity_registry, "state").state == "standby"
    assert float(_state(hass, entity_registry, "charged_energy_total").state) == 2097.018
    assert float(_state(hass, entity_registry, "usable_charge_energy").state) == 5.867
    assert _state(hass, entity_registry, "available_charge_power").state == "2500"
    # no credentials -> no web sensors
    assert entity_registry.async_get_entity_id("sensor", DOMAIN, "123456789_soh") is None


async def test_web_sensors(hass, entity_registry: er.EntityRegistry, mock_modbus, mock_web):
    await _setup(hass, {**DATA, "username": "u", "password": "p"})
    assert _state(hass, entity_registry, "soh").state == "97"
    assert _state(hass, entity_registry, "cycles").state == "358"
    assert float(_state(hass, entity_registry, "charged_energy").state) == 2.0
    assert float(_state(hass, entity_registry, "grid_import_energy").state) == 10.0
    assert _state(hass, entity_registry, "module_temperature").state == "21"
    errors = _state(hass, entity_registry, "active_errors")
    assert errors.state == "1"
    assert errors.attributes["errors"][0]["code"] == "ERR_TEST"
    # counters missing on the device are not created
    assert (
        entity_registry.async_get_entity_id("sensor", DOMAIN, "123456789_discharged_energy") is None
    )


async def test_unload(hass, mock_modbus, mock_web):
    entry = await _setup(hass, DATA)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_setup_retry_when_unreachable(hass, mock_modbus, mock_web):
    mock_modbus.side_effect = VartaConnectionError("down")
    entry = MockConfigEntry(domain=DOMAIN, unique_id="123456789", data=DATA)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_web_auth_failure_starts_reauth(hass, mock_modbus, mock_web):
    entry = await _setup(hass, {**DATA, "username": "u", "password": "p"})
    mock_web.side_effect = VartaAuthError("expired")
    await entry.runtime_data.web.async_refresh()
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_web_unreachable_keeps_modbus(hass, entity_registry, mock_modbus, mock_web):
    entry = await _setup(hass, {**DATA, "username": "u", "password": "p"})
    mock_web.side_effect = VartaConnectionError("down")
    await entry.runtime_data.web.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entity_registry, "soh").state == "unavailable"
    assert _state(hass, entity_registry, "soc").state == "55"


async def test_info_unreachable(hass, entity_registry, mock_modbus, mock_web):
    with patch("pyvartapulseneo.WebClient.info", AsyncMock(side_effect=VartaConnectionError("x"))):
        await _setup(hass, DATA)
    assert _state(hass, entity_registry, "soc").state == "55"


async def test_diagnostics_redact_credentials(hass, mock_modbus, mock_web):
    entry = await _setup(hass, {**DATA, "username": "u", "password": "p"})
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["password"] == "**REDACTED**"
    assert diag["entry"]["username"] == "**REDACTED**"
    assert diag["modbus"]["soc"] == 55


async def test_web_down_at_startup_adds_sensors_later(
    hass, entity_registry, mock_modbus, mock_web, caplog
):
    data = mock_web.return_value
    mock_web.side_effect = VartaConnectionError("down")
    entry = await _setup(hass, {**DATA, "username": "u", "password": "p"})
    assert entry.state is ConfigEntryState.LOADED
    assert _state(hass, entity_registry, "soc").state == "55"
    assert entity_registry.async_get_entity_id("sensor", DOMAIN, "123456789_soh") is None

    mock_web.side_effect = None
    mock_web.return_value = data
    await entry.runtime_data.web.async_refresh()
    await hass.async_block_till_done()
    await entry.runtime_data.web.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, entity_registry, "soh").state != "unavailable"
    assert "already exists" not in caplog.text


async def test_web_login_rejected_at_startup_starts_reauth(hass, mock_modbus, mock_web):
    mock_web.side_effect = VartaAuthError("rejected")
    entry = await _setup(hass, {**DATA, "username": "u", "password": "p"})
    assert entry.state is ConfigEntryState.LOADED
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]
