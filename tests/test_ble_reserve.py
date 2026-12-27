"""Tests for the Bluetooth reserve every Wi-Fi device gets on its own."""

import asyncio
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from Crypto.Cipher import AES
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tuya_selfhost.ble import transport as transport_module
from custom_components.tuya_selfhost.ble.discovery import MANUFACTURER_ID, SERVICE_UUID
from custom_components.tuya_selfhost.ble.reserve import (
    DATA,
    Radios,
    datapoint_types,
    known_uuid,
    radio_address,
)
from custom_components.tuya_selfhost.ble.const import TuyaBLEDataPointType
from custom_components.tuya_selfhost.ble.transport import TuyaBleTransport
from custom_components.tuya_selfhost.ble.tuya_ble import TuyaBLEDevice
from custom_components.tuya_selfhost.const import DOMAIN

FENCE_RADIO = "C4:82:E1:BC:A1:D2"
UUID = "tuya5f0b9a3e21c4"


def _advert(address, uuid=None):
    """What a Tuya combo module broadcasts; the uuid only comes in the scan response."""
    payload = b"\x01" + b"productkey123456"
    manufacturer = {}
    if uuid:
        key = hashlib.md5(payload[1:]).digest()  # noqa: S324 - the protocol uses md5
        manufacturer[MANUFACTURER_ID] = b"\x00" * 6 + AES.new(
            key, AES.MODE_CBC, key
        ).encrypt(uuid.encode())
    return SimpleNamespace(
        address=address,
        service_data={SERVICE_UUID: payload},
        manufacturer_data=manufacturer,
    )


def test_radio_sits_one_address_above_wifi():
    assert radio_address("C4:82:E1:BC:A1:D1") == FENCE_RADIO
    assert radio_address("aa:00:00:00:00:ff") == "AA:00:00:00:01:00"


async def test_a_radio_heard_becomes_the_running_devices_reserve(hass):
    radios = Radios(hass)
    device = MagicMock()
    hass.data[DOMAIN] = {"fence": {"device": device}}
    radios.expected[FENCE_RADIO] = "fence"

    radios._on_advert(_advert(FENCE_RADIO), None)

    assert radios.reserves == {"fence": FENCE_RADIO}
    assert FENCE_RADIO not in radios.expected
    device.attach_reserve.assert_called_once_with(FENCE_RADIO)


async def test_the_uuid_is_kept_the_one_time_it_gets_through(hass):
    radios = Radios(hass)
    radios.reserves["fence"] = FENCE_RADIO

    radios._on_advert(_advert(FENCE_RADIO, UUID), None)
    radios._on_advert(_advert(FENCE_RADIO), None)

    assert radios.uuids == {FENCE_RADIO: UUID}


async def test_strangers_are_ignored(hass):
    radios = Radios(hass)

    radios._on_advert(_advert("11:22:33:44:55:66", UUID), None)

    assert radios.reserves == {}
    assert radios.uuids == {}


async def test_refresh_expects_the_radio_of_each_wifi_device(hass):
    for title, data, options in [
        ("Fence", {"device_id": "fence", "host": "10.0.0.4"}, {}),
        (
            "Manual",
            {"device_id": "manual", "host": "10.0.0.5"},
            {"ble": "AA:BB:CC:DD:EE:FF"},
        ),
        ("Child", {"device_id": "gw", "host": "10.0.0.6", "device_cid": "c1"}, {}),
        ("Offline", {"device_id": "off", "host": "10.0.0.7"}, {}),
        ("Known", {"device_id": "known", "host": "10.0.0.8"}, {}),
    ]:
        MockConfigEntry(
            domain=DOMAIN, title=title, data=data, options=options
        ).add_to_hass(hass)
    responding = {"device": MagicMock(is_responding=True)}
    hass.data[DOMAIN] = {key: responding for key in ("fence", "manual", "off", "known")}
    radios = Radios(hass)
    radios.reserves["known"] = "AA:00:00:00:00:09"
    arp = {
        "10.0.0.4": "C4:82:E1:BC:A1:D1",
        "10.0.0.5": "AA:BB:CC:DD:EE:FE",
        "10.0.0.6": "AA:00:00:00:00:06",
        "10.0.0.8": "AA:00:00:00:00:08",
    }
    with patch(
        "custom_components.tuya_selfhost.ble.reserve.arp_table", return_value=arp
    ):
        await radios.async_refresh()

    assert radios.expected == {FENCE_RADIO: "fence"}
    assert radios.manual == {"AA:BB:CC:DD:EE:FF"}


async def test_credentials_fall_back_to_the_uuid_heard_before(hass):
    radios = Radios(hass)
    hass.data[DATA] = radios
    transport = TuyaBleTransport(hass, FENCE_RADIO, "fence", "0123456789abcdef")

    with pytest.raises(ConnectionError):
        transport._credentials(_advert(FENCE_RADIO))

    assert transport._credentials(_advert(FENCE_RADIO, UUID)).uuid == UUID
    assert known_uuid(hass, FENCE_RADIO) == UUID
    assert transport._credentials(_advert(FENCE_RADIO)).uuid == UUID


async def test_a_silent_radio_gets_a_moment_before_giving_up(hass):
    transport = TuyaBleTransport(hass, FENCE_RADIO, "fence", "0123456789abcdef")
    bluetooth = MagicMock()
    bluetooth.async_ble_device_from_address.return_value = None

    async def silent(*_args):
        raise TimeoutError

    bluetooth.async_process_advertisements = MagicMock(side_effect=silent)
    with patch.object(transport_module, "bluetooth", bluetooth):
        with pytest.raises(ConnectionError, match="out of Bluetooth range"):
            await transport._async_connect()

    assert bluetooth.async_process_advertisements.call_args.args[4] == (
        transport_module.HEAR_TIMEOUT
    )


LAMP_MODEL = [
    {"id": 20, "type": "Boolean", "format": "{}"},
    {"id": 21, "type": "Enum", "format": json.dumps({"range": ["white", "colour"]})},
    {"id": 24, "type": "String", "format": "{}"},
    {"id": 33, "type": "Raw", "format": "{}"},
    {"id": 40, "type": "Bitmap", "format": "{}"},
]


def test_only_what_the_value_cannot_tell_is_kept():
    assert datapoint_types(LAMP_MODEL) == {
        "21": ["white", "colour"],
        "33": "raw",
        "40": "bitmap",
    }


def _lamp(hass, types):
    radios = Radios(hass)
    if types is not None:
        radios.types["lamp"] = types
    hass.data[DATA] = radios
    return TuyaBleTransport(hass, FENCE_RADIO, "lamp", "0123456789abcdef")


@pytest.mark.parametrize(
    ("dp_id", "wifi", "kind", "radio"),
    [
        ("20", True, TuyaBLEDataPointType.DT_BOOL, True),
        ("22", 500, TuyaBLEDataPointType.DT_VALUE, 500),
        ("21", "colour", TuyaBLEDataPointType.DT_ENUM, 1),
        ("24", "00dc03e803e8", TuyaBLEDataPointType.DT_STRING, "00dc03e803e8"),
        ("33", "AAEC", TuyaBLEDataPointType.DT_RAW, b"\x00\x01\x02"),
        ("40", 5, TuyaBLEDataPointType.DT_BITMAP, b"\x00\x00\x00\x05"),
    ],
)
async def test_every_kind_of_value_crosses_both_ways(hass, dp_id, wifi, kind, radio):
    transport = _lamp(hass, datapoint_types(LAMP_MODEL))
    assert transport._for_radio(dp_id, wifi) == (kind, radio)

    datapoint = SimpleNamespace(id=int(dp_id), type=kind, value=radio)
    assert transport._as_dps([datapoint]) == {dp_id: wifi}


async def test_a_mode_is_refused_while_its_number_is_unknown(hass):
    transport = _lamp(hass, None)
    assert transport._for_radio("20", True) == (TuyaBLEDataPointType.DT_BOOL, True)
    with pytest.raises(ConnectionError, match="not known yet"):
        transport._for_radio("21", "colour")
    mode = SimpleNamespace(id=21, type=TuyaBLEDataPointType.DT_ENUM, value=1)
    assert transport._as_dps([mode]) == {}


async def test_the_values_of_one_command_go_together(hass):
    transport = _lamp(hass, datapoint_types(LAMP_MODEL))
    device = TuyaBLEDevice(None, SimpleNamespace(address=FENCE_RADIO))
    device._send_datapoints = AsyncMock()
    transport._device = device

    answer = await hass.async_add_executor_job(
        transport.set_multiple_values, {"20": True, "21": "colour"}
    )

    device._send_datapoints.assert_awaited_once_with([20, 21])
    assert answer == {"dps": {"20": True, "21": "colour"}}


async def test_a_command_given_up_does_not_go_out_later(hass):
    transport = _lamp(hass, {})
    ended = []

    async def slow():
        try:
            await asyncio.sleep(30)
        finally:
            ended.append(True)

    with patch.object(transport_module, "CALL_TIMEOUT", 0.05):
        with pytest.raises(ConnectionError, match="too long"):
            await hass.async_add_executor_job(lambda: transport._run(slow()))
    await hass.async_block_till_done()
    assert ended == [True]


async def test_the_account_is_asked_once_per_device(hass):
    for device_id, extra in [("lamp", {}), ("pump", {}), ("child", {"device_cid": "c"})]:
        MockConfigEntry(
            domain=DOMAIN, title=device_id, data={"device_id": device_id, **extra}
        ).add_to_hass(hass)
    radios = Radios(hass)
    radios.reserves = {"lamp": FENCE_RADIO, "child": FENCE_RADIO}
    with patch("custom_components.tuya_selfhost.cloud.Cloud") as cloud:
        ask = cloud.return_value.async_get_datamodel = AsyncMock(
            return_value=LAMP_MODEL
        )
        await radios.async_learn_types()
        ask.assert_not_awaited()

        hass.data[DOMAIN] = {"auth_cache": {"user_code": "x"}}
        await radios.async_learn_types()
        await radios.async_learn_types()
        ask.assert_awaited_once_with("lamp")
    assert radios.types["lamp"]["21"] == ["white", "colour"]


async def test_in_range_is_what_the_radio_hears_now(hass):
    transport = _lamp(hass, {})
    assert not transport.in_range
    hass.config.components.add("bluetooth")
    bluetooth = MagicMock()
    bluetooth.async_address_present.return_value = True
    with patch.object(transport_module, "bluetooth", bluetooth):
        assert transport.in_range


async def test_a_stale_address_does_not_lend_the_neighbours_radio(hass):
    MockConfigEntry(
        domain=DOMAIN, title="Pump", data={"device_id": "pump", "host": "10.0.0.4"}
    ).add_to_hass(hass)
    pump = MagicMock(is_responding=False)
    hass.data[DOMAIN] = {"pump": {"device": pump}}
    radios = Radios(hass)
    arp = {"10.0.0.4": "C4:82:E1:BC:A1:D1"}
    with patch(
        "custom_components.tuya_selfhost.ble.reserve.arp_table", return_value=arp
    ):
        await radios.async_refresh()
        assert radios.expected == {}

        radios.reserves["pump"] = "A8:80:55:00:00:01"
        await radios.async_refresh()
        assert radios.reserves == {"pump": "A8:80:55:00:00:01"}

        pump.is_responding = True
        await radios.async_refresh()
    pump.drop_reserve.assert_called_once()
    assert radios.reserves == {}
    assert radios.expected == {FENCE_RADIO: "pump"}
