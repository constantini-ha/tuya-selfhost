"""Choosing how a device is reached: Wi-Fi, Bluetooth, or one after the other."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback

from .ble.reserve import reserve_address
from .const import (
    CONF_BLE,
    CONF_DEVICE_CID,
    CONF_DEVICE_ID,
    CONF_LINK,
    DOMAIN,
    LINK_BLE,
    LINKS,
)

READY = f"{DOMAIN}_link"


@callback
def async_setup_link(hass: HomeAssistant) -> None:
    """Register the command, once per Home Assistant run."""
    if hass.data.get(READY):
        return
    hass.data[READY] = True
    websocket_api.async_register_command(hass, websocket_set_link)


def can_choose_link(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Not a sub-device nor its gateway: those only talk through the gateway's Wi-Fi."""
    if config.get(CONF_DEVICE_CID) or not config.get(CONF_HOST):
        return False
    return not any(
        entry.data.get(CONF_DEVICE_CID)
        and entry.data.get(CONF_DEVICE_ID) == config.get(CONF_DEVICE_ID)
        for entry in hass.config_entries.async_entries(DOMAIN)
    )


def has_radio(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Whether a Bluetooth radio is known, typed by hand or learned."""
    return bool(
        config.get(CONF_BLE) or reserve_address(hass, config.get(CONF_DEVICE_ID))
    )


def refusal(hass: HomeAssistant, entry: ConfigEntry | None, link: str) -> str | None:
    """Why this device cannot take this link, or None when it can."""
    if entry is None or entry.domain != DOMAIN:
        return "not_found"
    config = {**entry.data, **entry.options}
    if not can_choose_link(hass, config):
        return "not_supported"
    # The radio is learned while Wi-Fi works, so cutting Wi-Fi first would strand the device.
    if link == LINK_BLE and not has_radio(hass, config):
        return "no_radio"
    return None


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/link/set",
        vol.Required("entry_id"): str,
        vol.Required("link"): vol.In(LINKS),
    }
)
@callback
def websocket_set_link(hass, connection, msg) -> None:
    """Save the choice; the running device follows through the update listener."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if reason := refusal(hass, entry, msg["link"]):
        connection.send_error(msg["id"], reason, reason)
        return
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_LINK: msg["link"]}
    )
    # Nobody listens yet on a device that never finished starting.
    if entry.state is ConfigEntryState.SETUP_RETRY:
        hass.config_entries.async_schedule_reload(entry.entry_id)
    connection.send_result(msg["id"], {"link": msg["link"]})
