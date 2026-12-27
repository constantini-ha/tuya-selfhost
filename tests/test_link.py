"""Tests for choosing how a device is reached."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from custom_components.tuya_selfhost import LOADED_SETTINGS, async_update_entry
from custom_components.tuya_selfhost.const import DOMAIN
from custom_components.tuya_selfhost.helpers.discovery import TuyaLANRediscovery
from custom_components.tuya_selfhost.link import refusal, websocket_set_link


def _entry(name, options=None, cid=None, host="10.0.0.2"):
    data = {"device_id": name, "host": host, "local_key": "key"}
    if cid:
        data["device_cid"] = cid
    return SimpleNamespace(
        entry_id=name,
        title=name,
        domain=DOMAIN,
        data=data,
        options=options or {},
        state=None,
    )


def _hass(*entries, reserves=None, devices=None):
    hass = MagicMock()
    hass.data = {
        f"{DOMAIN}_radios": SimpleNamespace(reserves=reserves or {}),
        DOMAIN: {name: {"device": device} for name, device in (devices or {}).items()},
    }
    hass.config_entries.async_entries.return_value = list(entries)
    hass.config_entries.async_get_entry.side_effect = lambda entry_id: next(
        (entry for entry in entries if entry.entry_id == entry_id), None
    )
    return hass


@pytest.mark.parametrize(
    ("entry_id", "link", "reason"),
    [
        ("heard", "ble", None),
        ("typed", "ble", None),
        ("never", "ble", "no_radio"),
        ("never", "wifi", None),
        ("child", "wifi", "not_supported"),
        ("gateway", "wifi", "not_supported"),
        ("missing", "auto", "not_found"),
    ],
)
def test_only_what_the_device_can_do(entry_id, link, reason):
    child = _entry("child", cid="abc")
    child.data["device_id"] = "gateway"
    hass = _hass(
        _entry("heard"),
        _entry("typed", {"ble": "AA:00:00:00:00:02"}),
        _entry("never"),
        _entry("gateway"),
        child,
        reserves={"heard": "AA:00:00:00:00:04"},
    )
    entry = hass.config_entries.async_get_entry(entry_id)
    assert refusal(hass, entry, link) == reason


def test_the_choice_is_saved_next_to_the_other_options():
    entry = _entry("heard", {"poll_only": True})
    hass = _hass(entry, reserves={"heard": "AA:00:00:00:00:04"})
    connection = MagicMock()
    command = websocket_set_link.__wrapped__
    command(hass, connection, {"id": 1, "entry_id": "heard", "link": "ble"})
    hass.config_entries.async_update_entry.assert_called_once_with(
        entry, options={"poll_only": True, "link": "ble"}
    )
    connection.send_result.assert_called_once_with(1, {"link": "ble"})

    hass.config_entries.async_update_entry.reset_mock()
    command(hass, connection, {"id": 2, "entry_id": "gone", "link": "ble"})
    hass.config_entries.async_update_entry.assert_not_called()
    connection.send_error.assert_called_once()


async def test_a_new_link_reaches_the_running_device_without_a_reload():
    device = MagicMock()
    entry = _entry("heard", {"link": "ble"})
    hass = _hass(entry, devices={"heard": device})
    hass.data[LOADED_SETTINGS] = {"heard": dict(entry.data)}

    await async_update_entry(hass, entry)
    device.set_link.assert_called_once_with("ble")
    hass.config_entries.async_schedule_reload.assert_not_called()

    entry.options = {}
    await async_update_entry(hass, entry)
    device.set_link.assert_called_with("auto")

    entry.options = {"link": "ble", "host": "10.0.0.9"}
    await async_update_entry(hass, entry)
    hass.config_entries.async_schedule_reload.assert_called_once_with("heard")


def test_a_device_cut_from_wifi_is_not_looked_for_there():
    hass = _hass(_entry("lost"), _entry("cut", {"link": "ble"}))
    looked_for = [
        device for _, device in TuyaLANRediscovery(hass)._unreachable_entries()
    ]
    assert looked_for == ["lost"]
