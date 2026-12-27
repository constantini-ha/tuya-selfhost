"""Services for Tuya Local integration."""

import asyncio
import logging
from functools import partial
from typing import Any

import voluptuous as vol
from homeassistant.components import infrared
from homeassistant.components.remote import (
    ATTR_DELAY_SECS,
    DEFAULT_DELAY_SECS,
)
from homeassistant.components.remote import DOMAIN as REMOTE_DOMAIN
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import service

from .ble.discovery import uuid_from_advertisement
from .ble.reserve import DATA as RADIOS
from .ble.reserve import radio_address
from .const import (
    CONF_BLE,
    CONF_DEVICE_CID,
    CONF_DEVICE_ID,
    CONF_LINK,
    DOMAIN,
    LINK_AUTO,
)
from .device import get_device_id
from .helpers.arp import arp_table
from .infrared import TuyaRemoteCommand
from .link import can_choose_link
from .remote import FLAG_SAVE_DELAY, TuyaLocalRemote
from .remote_keys import (
    OBJECT_ID_PREFIX,
    SCENE_PREFIX,
    _alexa_config,
    async_announce_to_alexa,
    async_forget_in_alexa,
)

REMOTE_SEND_IR_COMMAND_SCHEMA = {
    vol.Required("emitter_entity_id"): cv.entity_id,
    vol.Required("command"): str,
    vol.Optional("device"): str,
}

_LOGGER = logging.getLogger(__name__)


async def async_setup_services(hass: HomeAssistant, entities: list[str]):
    """Set up services for the Tuya Local integration."""
    if "remote" in entities:
        service.async_register_platform_entity_service(
            hass,
            DOMAIN,
            "send_learned_ir_command",
            entity_domain=REMOTE_DOMAIN,
            schema=REMOTE_SEND_IR_COMMAND_SCHEMA,
            func=async_handle_send_ir_command,
        )
    hass.services.async_register(
        DOMAIN,
        "alexa_config",
        partial(async_handle_alexa_config, hass),
        schema=vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "alexa_announce",
        partial(async_handle_alexa_announce, hass),
        schema=vol.Schema(
            {vol.Optional("forget"): vol.All(cv.ensure_list, [cv.string])}
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "network_report",
        partial(async_handle_network_report, hass),
        schema=vol.Schema({}),
        supports_response=SupportsResponse.ONLY,
    )
    return True


# What a Tuya radio advertises: combo modules use a201, Bluetooth-only ones fd50.
TUYA_BLE_SERVICES = (
    "0000a201-0000-1000-8000-00805f9b34fb",
    "0000fd50-0000-1000-8000-00805f9b34fb",
)
TUYA_BLE_MANUFACTURER = 0x07D0

# Domains the Alexa Smart Home integration can expose.
ALEXA_DOMAINS = frozenset(
    {
        "binary_sensor",
        "button",
        "climate",
        "cover",
        "fan",
        "humidifier",
        "light",
        "lock",
        "sensor",
        "switch",
        "vacuum",
        "water_heater",
    }
)


async def async_handle_alexa_config(hass: HomeAssistant, call: ServiceCall):
    """Build an alexa: block covering every Tuya Selfhost entity."""
    registry = er.async_get(hass)
    entities = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        for item in er.async_entries_for_config_entry(registry, entry.entry_id):
            if item.disabled_by or item.hidden_by or item.domain not in ALEXA_DOMAINS:
                continue
            entities.append(item.entity_id)
    entities.sort()

    lines = [
        "alexa:",
        "  smart_home:",
        f"    locale: {hass.config.language}  # check against your Alexa account",
        "    # Proactive state reporting: without these three the Alexa app shows",
        "    # a stale state when something changes outside Alexa. The credentials",
        "    # come from your skill: Build > Permissions > Send Alexa Events.",
        "    # endpoint: https://api.amazonalexa.com/v3/events",
        "    # client_id: !secret alexa_client_id",
        "    # client_secret: !secret alexa_client_secret",
        "    filter:",
        "      # Every remote key lands under this prefix, so keys learned later",
        "      # are already covered: Alexa only has to discover devices again.",
        "      include_entity_globs:",
        f"        - button.{OBJECT_ID_PREFIX}_*",
        f"        - switch.{OBJECT_ID_PREFIX}_*",
        "      # Scenes made in the panel are scripts under this prefix.",
        f"        - script.{SCENE_PREFIX}*",
        "      include_entities:",
    ]
    lines += [f"        - {entity_id}" for entity_id in entities]
    lines += [
        "    # No names here: Alexa says the name given in the panel, and a name",
        "    # under entity_config would keep a rename there from reaching it.",
    ]

    return {"yaml": "\n".join(lines), "entity_count": len(entities)}


async def async_handle_alexa_announce(hass: HomeAssistant, call: ServiceCall):
    """Hand every remote key and panel scene to Alexa, without waiting for a discovery.

    `forget` drops endpoints Alexa still shows for keys that no longer exist —
    a scene deleted here leaves no trace there.
    """
    forget = call.data.get("forget") or []
    forgotten = await async_forget_in_alexa(hass, list(forget))

    registry = er.async_get(hass)
    entity_ids = [
        item.entity_id
        for entry in hass.config_entries.async_entries(DOMAIN)
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
        if item.entity_id.startswith(
            (f"button.{OBJECT_ID_PREFIX}_", f"switch.{OBJECT_ID_PREFIX}_")
        )
        and not item.disabled_by
        and not item.hidden_by
    ]
    scenes = [
        entity_id
        for entity_id in hass.states.async_entity_ids("script")
        if entity_id.startswith(f"script.{SCENE_PREFIX}")
    ]
    config = _alexa_config(hass)
    try:
        exposed = bool(config and config.should_expose(f"script.{SCENE_PREFIX}probe"))
    except Exception:  # an internal reach, like the rest of the Alexa glue
        exposed = False
    sent = await async_announce_to_alexa(hass, entity_ids + (scenes if exposed else []))
    return {
        "entity_count": len(entity_ids),
        "scene_count": len(scenes),
        "alexa": config is not None,
        "scenes_exposed": exposed,
        "sent": sent,
        "forgotten": len(forget) if forgotten else 0,
    }


def _host_sort_key(device: dict) -> list[int]:
    """Sort by IP, pushing anything unparseable to the end."""
    parts = device["host"].split(".")
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        return [int(p) for p in parts]
    return [999, 999, 999, 999]


async def async_handle_network_report(hass: HomeAssistant, call: ServiceCall):
    """List configured devices with their MAC and whether they answer here."""
    arp = await hass.async_add_executor_job(arp_table)
    entries = hass.config_entries.async_entries(DOMAIN)
    gateways = {
        entry.data.get(CONF_DEVICE_ID)
        for entry in entries
        if entry.data.get(CONF_DEVICE_CID)
    }

    devices = []
    for entry in entries:
        config = {**entry.data, **entry.options}
        host = config.get(CONF_HOST) or ""
        mac = arp.get(host)
        if config.get(CONF_DEVICE_CID):
            role, note = "sub-device", "reached through its gateway"
        elif config.get(CONF_DEVICE_ID) in gateways:
            role, note = "gateway", "other devices depend on it, and it needs the cloud"
        else:
            role, note = "device", "controlled locally"
        runtime = (hass.data.get(DOMAIN) or {}).get(get_device_id(config)) or {}
        device = runtime.get("device")
        devices.append(
            {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "host": host,
                "mac": mac,
                "on_lan": mac is not None,
                "role": role,
                "block_recommended": role == "device",
                "note": note,
                "local": bool(device and device.is_responding),
                "link": config.get(CONF_LINK, LINK_AUTO)
                if can_choose_link(hass, config)
                else None,
            }
        )

    devices.sort(key=_host_sort_key)
    return {"devices": devices, "bluetooth": _bluetooth_report(hass, entries, arp)}


def _owner(entry) -> dict:
    """Whose radio it is and whether it may be used; empty for one not set up here."""
    return {
        "entry_id": entry.entry_id if entry else None,
        "name": entry.title if entry else None,
        "link": entry.options.get(CONF_LINK, LINK_AUTO) if entry else None,
    }


def _bluetooth_report(hass: HomeAssistant, entries, arp: dict) -> dict:
    """Say which Tuya radios Home Assistant's Bluetooth hears right now.

    A Wi-Fi device with a combo module shows up here too, at its Wi-Fi MAC plus
    one, which is how a heard radio gets the name of a configured device.
    """
    try:
        from homeassistant.components import bluetooth

        heard = list(bluetooth.async_discovered_service_info(hass, connectable=False))
        available = bluetooth.async_scanner_count(hass, connectable=False) > 0
    except Exception:  # no Bluetooth integration, or none set up
        return {"available": False, "radios": []}

    learned = hass.data.get(RADIOS)
    learned_reserves = learned.reserves if learned else {}
    uuids = learned.uuids if learned else {}
    owners: dict[str, tuple[Any, bool]] = {}
    # Wi-Fi devices whose radio address is not known yet still get a row.
    unplaced: list = []
    for entry in entries:
        config = {**entry.data, **entry.options}
        if config.get(CONF_DEVICE_CID) or not config.get(CONF_HOST):
            continue
        reserve = (
            config.get(CONF_BLE)
            or learned_reserves.get(config.get(CONF_DEVICE_ID))
            or ""
        ).upper()
        if reserve:
            owners[reserve] = (entry, True)
        mac = arp.get(config.get(CONF_HOST) or "")
        if mac:
            owners.setdefault(radio_address(mac), (entry, False))
        elif not reserve:
            unplaced.append(entry)

    radios = []
    seen = set()
    for info in heard:
        address = info.address.upper()
        tuya = (
            any(uuid in (info.service_uuids or []) for uuid in TUYA_BLE_SERVICES)
            or any(uuid in (info.service_data or {}) for uuid in TUYA_BLE_SERVICES)
            or TUYA_BLE_MANUFACTURER in (info.manufacturer_data or {})
        )
        if address not in owners and not tuya:
            continue
        entry, reserve = owners.get(address, (None, False))
        seen.add(address)
        radios.append(
            {
                "address": address,
                **_owner(entry),
                "advertised": info.name if info.name != info.address else None,
                "rssi": info.rssi,
                "in_range": True,
                "reserve": reserve,
                # Bluetooth needs the uuid from the scan response, heard clearly at least once.
                "ready": address in uuids or uuid_from_advertisement(info) is not None,
            }
        )
    # Not heard now: a reserve is out of reach, any other device was never heard.
    named = {radio["entry_id"] for radio in radios}
    for address, (entry, reserve) in owners.items():
        if address in seen or (not reserve and entry.entry_id in named):
            continue
        named.add(entry.entry_id)
        radios.append(
            {
                "address": address,
                **_owner(entry),
                "advertised": None,
                "rssi": None,
                "in_range": False,
                "reserve": reserve,
                "ready": address in uuids,
            }
        )
    for entry in unplaced:
        radios.append(
            {
                "address": None,
                **_owner(entry),
                "advertised": None,
                "rssi": None,
                "in_range": False,
                "reserve": False,
                "ready": False,
            }
        )
    radios.sort(
        key=lambda radio: (
            not radio["in_range"],
            not radio["reserve"],
            -(radio["rssi"] or -999),
            (radio["name"] or "").lower(),
        )
    )
    return {"available": available, "radios": radios}


async def async_handle_send_ir_command(entity, call: ServiceCall):
    """Action to send a saved remote command."""
    _LOGGER.info("Sending saved remote command: %s", call.data)

    if not isinstance(entity, TuyaLocalRemote):
        raise ValueError("Entity must be a tuya-local remote")
    if not entity._storage_loaded:
        await entity._async_load_storage()

    emitter = call.data.get("emitter_entity_id")
    device = call.data.get("device")
    command = call.data.get("command")
    delay = call.data.get(ATTR_DELAY_SECS, DEFAULT_DELAY_SECS)
    code_list = entity._extract_codes(
        [command], subdevice=device
    )  # Validate command and get code
    at_least_one_sent = False
    for codes in code_list:
        if at_least_one_sent:
            await asyncio.sleep(delay)
        if len(codes) > 1:
            code = codes[entity._flags[device]]
            entity._flags[device] ^= 1
        else:
            code = codes[0]
        if code.startswith("rf:"):
            _LOGGER.error("RF emitters are not yet supported by this service")
            continue
        await infrared.async_send_command(
            entity.hass, emitter, TuyaRemoteCommand(code=code)
        )
        at_least_one_sent = True

        if at_least_one_sent:
            entity._flag_storage.async_delay_save(
                lambda: entity._flags, FLAG_SAVE_DELAY
            )
