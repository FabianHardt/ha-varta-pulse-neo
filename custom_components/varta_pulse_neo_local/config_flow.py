from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_USERNAME,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import WebApiAuthError, WebApiClient, WebApiError
from .const import (
    CONF_UNIT_ID,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UNIT_ID,
    DOMAIN,
    MODEL,
)
from .modbus import ModbusClient, ModbusError, read_all

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
        vol.Required(CONF_UNIT_ID, default=DEFAULT_UNIT_ID): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=255)
        ),
        vol.Optional(CONF_USERNAME): str,
        vol.Optional(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)

REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_USERNAME): str, vol.Required(CONF_PASSWORD): str})


class VartaPulseNeoConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _check_modbus(self, data: Mapping[str, Any]) -> str:
        client = ModbusClient(data[CONF_HOST], data[CONF_PORT], data[CONF_UNIT_ID])
        try:
            return (await read_all(client)).serial
        finally:
            await client.close()

    async def _check_web(self, host: str, username: str, password: str) -> None:
        client = WebApiClient(
            async_create_clientsession(
                self.hass, verify_ssl=False, cookie_jar=aiohttp.CookieJar(unsafe=True)
            ),
            host,
            username,
            password,
        )
        await client.login()
        await client.data()

    async def _validate(self, user_input: dict[str, Any]) -> tuple[str | None, dict[str, str]]:
        has_user = bool(user_input.get(CONF_USERNAME))
        has_pass = bool(user_input.get(CONF_PASSWORD))
        if has_user != has_pass:
            return None, {"base": "incomplete_credentials"}
        try:
            serial = await self._check_modbus(user_input)
            if has_user:
                await self._check_web(
                    user_input[CONF_HOST], user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
                )
        except ModbusError:
            return None, {"base": "cannot_connect"}
        except WebApiAuthError:
            return None, {"base": "invalid_auth"}
        except WebApiError:
            return None, {"base": "web_cannot_connect"}
        return serial, {}

    @staticmethod
    def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in user_input.items() if v not in (None, "")}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            serial, errors = await self._validate(user_input)
            if not errors:
                await self.async_set_unique_id(serial)
                # The entry's update listener reloads it; a second reload from the flow is reported
                # as a bug by Home Assistant.
                self._abort_if_unique_id_configured(
                    updates={CONF_HOST: user_input[CONF_HOST]}, reload_on_update=False
                )
                return self.async_create_entry(title=f"VARTA {MODEL}", data=self._clean(user_input))
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            if (
                not user_input.get(CONF_PASSWORD)
                and user_input.get(CONF_USERNAME)
                and user_input[CONF_USERNAME] == entry.data.get(CONF_USERNAME)
            ):
                user_input = {**user_input, CONF_PASSWORD: entry.data[CONF_PASSWORD]}
            serial, errors = await self._validate(user_input)
            if not errors:
                await self.async_set_unique_id(serial)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                self.hass.config_entries.async_update_entry(entry, data=self._clean(user_input))
                return self.async_abort(reason="reconfigure_successful")
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA,
                {k: v for k, v in (user_input or entry.data).items() if k != CONF_PASSWORD},
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            try:
                await self._check_web(
                    entry.data[CONF_HOST],
                    user_input[CONF_USERNAME],
                    user_input[CONF_PASSWORD],
                )
            except WebApiAuthError:
                errors["base"] = "invalid_auth"
            except WebApiError:
                errors["base"] = "web_cannot_connect"
            else:
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, **user_input}
                )
                return self.async_abort(reason="reauth_successful")
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return VartaPulseNeoOptionsFlow()


class VartaPulseNeoOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                        vol.Coerce(int), vol.Range(min=2, max=300)
                    )
                }
            ),
        )
