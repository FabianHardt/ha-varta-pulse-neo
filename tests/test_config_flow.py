from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.varta_pulse_neo.api import WebApiAuthError
from custom_components.varta_pulse_neo.const import DOMAIN
from custom_components.varta_pulse_neo.modbus import ModbusError

USER_INPUT = {"host": "192.0.2.10", "port": 502, "unit_id": 1}


async def _start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_modbus_only(hass, mock_modbus, mock_web):
    result = await _start(hass)
    with patch("custom_components.varta_pulse_neo.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == "123456789"


async def test_with_credentials(hass, mock_modbus, mock_web):
    result = await _start(hass)
    user_input = {**USER_INPUT, "username": "user", "password": "secret"}
    with patch("custom_components.varta_pulse_neo.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["username"] == "user"


async def test_cannot_connect(hass):
    result = await _start(hass)
    with patch(
        "custom_components.varta_pulse_neo.config_flow.read_all",
        AsyncMock(side_effect=ModbusError("down")),
    ):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_invalid_auth(hass, mock_modbus):
    result = await _start(hass)
    with patch(
        "custom_components.varta_pulse_neo.api.WebApiClient.login",
        AsyncMock(side_effect=WebApiAuthError("no")),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**USER_INPUT, "username": "u", "password": "p"}
        )
    assert result["errors"] == {"base": "invalid_auth"}


async def test_incomplete_credentials(hass, mock_modbus):
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "username": "u"}
    )
    assert result["errors"] == {"base": "incomplete_credentials"}


async def test_already_configured(hass, mock_modbus):
    MockConfigEntry(domain=DOMAIN, unique_id="123456789", data=USER_INPUT).add_to_hass(hass)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="123456789", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with patch("custom_components.varta_pulse_neo.async_setup_entry", return_value=True):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"scan_interval": 30}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"scan_interval": 30}
