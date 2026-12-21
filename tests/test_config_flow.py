from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pyvartapulseneo import VartaAuthError, VartaConnectionError

from custom_components.varta_pulse_neo_local.const import DOMAIN

USER_INPUT = {"host": "192.0.2.10", "port": 502, "unit_id": 1}


async def _start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_modbus_only(hass, mock_modbus, mock_web):
    result = await _start(hass)
    with patch("custom_components.varta_pulse_neo_local.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == "123456789"


async def test_with_credentials(hass, mock_modbus, mock_web):
    result = await _start(hass)
    user_input = {**USER_INPUT, "username": "user", "password": "secret"}
    with patch("custom_components.varta_pulse_neo_local.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["username"] == "user"


async def _recovers(hass, result, user_input):
    with patch("custom_components.varta_pulse_neo_local.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    return result


async def test_cannot_connect(hass, mock_modbus, mock_web):
    result = await _start(hass)
    mock_modbus.side_effect = VartaConnectionError("down")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}
    mock_modbus.side_effect = None
    await _recovers(hass, result, USER_INPUT)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (VartaAuthError("no"), "invalid_auth"),
        (VartaConnectionError("down"), "web_cannot_connect"),
    ],
)
async def test_web_errors(hass, mock_modbus, mock_web, error, expected):
    user_input = {**USER_INPUT, "username": "u", "password": "p"}
    result = await _start(hass)
    mock_web.side_effect = error
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    assert result["errors"] == {"base": expected}
    mock_web.side_effect = None
    await _recovers(hass, result, user_input)


async def test_incomplete_credentials(hass, mock_modbus, mock_web):
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "username": "u"}
    )
    assert result["errors"] == {"base": "incomplete_credentials"}
    await _recovers(hass, result, USER_INPUT)


async def test_already_configured(hass, mock_modbus):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id="123456789", data={**USER_INPUT, "host": "192.0.2.99"}
    )
    entry.add_to_hass(hass)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data["host"] == USER_INPUT["host"]


def _entry(hass, **data):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="123456789", data={**USER_INPUT, **data})
    entry.add_to_hass(hass)
    return entry


async def test_reconfigure_new_host(hass, mock_modbus, mock_web):
    entry = _entry(hass, username="user", password="secret")
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    with patch("custom_components.varta_pulse_neo_local.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**USER_INPUT, "host": "192.0.2.20", "username": "user"}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["host"] == "192.0.2.20"
    assert entry.data["password"] == "secret"


async def test_reconfigure_drop_credentials(hass, mock_modbus, mock_web):
    entry = _entry(hass, username="user", password="secret")
    result = await entry.start_reconfigure_flow(hass)
    with patch("custom_components.varta_pulse_neo_local.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == USER_INPUT


async def test_reconfigure_wrong_device(hass, mock_modbus, mock_web):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="987654321", data=USER_INPUT)
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_device"
    assert entry.unique_id == "987654321"


async def test_reconfigure_loaded_entry_reloads_once(hass, mock_modbus, mock_web, caplog):
    entry = _entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "username": "u", "password": "p"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert entry.runtime_data.web is not None
    assert "update listener" not in caplog.text


async def test_reconfigure_error_recovers(hass, mock_modbus, mock_web):
    entry = _entry(hass)
    result = await entry.start_reconfigure_flow(hass)
    mock_modbus.side_effect = VartaConnectionError("down")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}
    mock_modbus.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["reason"] == "reconfigure_successful"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (VartaAuthError("no"), "invalid_auth"),
        (VartaConnectionError("down"), "web_cannot_connect"),
    ],
)
async def test_reauth(hass, mock_modbus, mock_web, error, expected):
    entry = _entry(hass, username="user", password="old")
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    credentials = {"username": "user", "password": "new"}
    mock_web.side_effect = error
    result = await hass.config_entries.flow.async_configure(result["flow_id"], credentials)
    assert result["errors"] == {"base": expected}
    mock_web.side_effect = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], credentials)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {**USER_INPUT, **credentials}
