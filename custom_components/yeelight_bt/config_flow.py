"""Config flow for yeelight_bt"""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.const import CONF_MAC, CONF_NAME
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import device_registry as dr

from .const import (
    CONF_ENTRY_MANUAL,
    CONF_ENTRY_METHOD,
    CONF_ENTRY_SCAN,
    CONF_MODEL,
    DOMAIN,
)
from .yeelightbt import (
    MODEL_BEDSIDE,
    MODEL_CANDELA,
    lamps_from_advertisements,
    model_from_name,
)

_LOGGER = logging.getLogger(__name__)


class Yeelight_btConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):  # type: ignore
    """Handle a config flow for yeelight_bt."""

    VERSION = 2

    @property
    def data_schema(self) -> vol.Schema:
        """Return the data schema for integration."""
        return vol.Schema({vol.Required(CONF_NAME): str, vol.Required(CONF_MAC): str})

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> FlowResult:
        """Handle the bluetooth discovery step."""
        _LOGGER.debug("Discovered bluetooth device: %s", discovery_info)
        await self.async_set_unique_id(dr.format_mac(discovery_info.address))
        self._abort_if_unique_id_configured()

        self.devices = [
            f"{discovery_info.address} ({model_from_name(discovery_info.name)})"
        ]
        return await self.async_step_device()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle a flow initialized by the user."""

        if user_input is None:
            schema = {
                vol.Required(CONF_ENTRY_METHOD): vol.In(
                    [CONF_ENTRY_SCAN, CONF_ENTRY_MANUAL]
                )
            }
            return self.async_show_form(step_id="user", data_schema=vol.Schema(schema))
        method = user_input[CONF_ENTRY_METHOD]
        _LOGGER.debug(f"Method selected: {method}")
        if method == CONF_ENTRY_SCAN:
            return await self.async_step_scan()
        else:
            self.devices = []
            return await self.async_step_device()

    async def async_step_scan(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the discovery by scanning."""
        if user_input is None:
            return self.async_show_form(step_id="scan")
        # Home Assistant's bluetooth integration already scans (adapters and
        # proxies); ask it for the lamps it has seen instead of scanning again
        lamps = lamps_from_advertisements(
            async_discovered_service_info(self.hass, connectable=True),
            self._async_current_ids(),
        )
        if not lamps:
            return self.async_abort(reason="no_devices_found")
        self.devices = [f"{lamp['address']} ({lamp['model']})" for lamp in lamps]
        return await self.async_step_device()

    async def async_step_device(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle setting up a device."""
        # _LOGGER.debug(f"User_input: {user_input}")
        if not user_input:
            schema_mac = str
            if self.devices:
                schema_mac = vol.In(self.devices)
            schema = vol.Schema(
                {vol.Required(CONF_NAME): str, vol.Required(CONF_MAC): schema_mac}
            )
            return self.async_show_form(step_id="device", data_schema=schema)

        # the list shows "<address> (<model>)": keep the model, it may be missing
        # in the advertisement later on
        model = user_input[CONF_MAC].partition("(")[2].rstrip(")")
        user_input[CONF_MAC] = user_input[CONF_MAC][:17]
        if model in (MODEL_BEDSIDE, MODEL_CANDELA):
            user_input[CONF_MODEL] = model
        unique_id = dr.format_mac(user_input[CONF_MAC])
        _LOGGER.debug(f"Yeelight UniqueID: {unique_id}")

        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured()

        return self.async_create_entry(title=user_input[CONF_NAME], data=user_input)
