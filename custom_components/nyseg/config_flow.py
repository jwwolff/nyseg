"""Config flow for NYSEG"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback

from .const import (
    CONF_PASSWORD,
    CONF_USERNAME,
    DEFAULT_NAME,
    DOMAIN,
)
from .coordinator import NysegConfigEntry


class NysegFlowHandler(ConfigFlow, domain=DOMAIN):
    """Handle NYSEG config flow."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: NysegConfigEntry,
    ) -> NysegOptionsFlowHandler:
        """Get the options flow for this handler."""
        return NysegOptionsFlowHandler(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            username = str(user_input[CONF_USERNAME]).strip()
            password = str(user_input[CONF_PASSWORD]).strip()
            if username and password:
                return self.async_create_entry(
                    title=DEFAULT_NAME,
                    data={
                        CONF_USERNAME: username,
                        CONF_PASSWORD: password,
                    },
                )
            errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="user",
            data_schema=_build_schema(user_input),
            errors=errors,
        )


class NysegOptionsFlowHandler(OptionsFlow):
    """Handle NYSEG options."""

    def __init__(self, config_entry: NysegConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}

        if user_input is not None:
            username = str(user_input[CONF_USERNAME]).strip()
            password = str(user_input[CONF_PASSWORD]).strip()
            if username and password:
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_USERNAME: username,
                        CONF_PASSWORD: password,
                    },
                )
            errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="init",
            data_schema=_build_schema(
                {
                    CONF_USERNAME: self.config_entry.options.get(
                        CONF_USERNAME,
                        self.config_entry.data.get(CONF_USERNAME, ""),
                    ),
                    CONF_PASSWORD: self.config_entry.options.get(
                        CONF_PASSWORD,
                        self.config_entry.data.get(CONF_PASSWORD, ""),
                    ),
                }
            ),
            errors=errors,
        )


def _build_schema(user_input: dict[str, Any] | None) -> vol.Schema:
    """Build the credential form schema."""

    defaults = user_input or {}
    return vol.Schema(
        {
            vol.Required(CONF_USERNAME, default=defaults.get(CONF_USERNAME, "")): str,
            vol.Required(CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, "")): str,
        }
    )
