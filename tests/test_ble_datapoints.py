"""Commands and reports over Bluetooth, down to the bytes."""

import asyncio
from struct import pack

import pytest
from bleak_retry_connector import BleakError

from custom_components.tuya_selfhost.ble.const import TuyaBLECode
from custom_components.tuya_selfhost.ble.exceptions import TuyaBLEDeviceError
from custom_components.tuya_selfhost.ble.tuya_ble import (
    TuyaBLEDataPoints,
    TuyaBLEDataPointType,
    TuyaBLEDevice,
)


def _device():
    device = object.__new__(TuyaBLEDevice)
    device._datapoints = TuyaBLEDataPoints(device)
    return device


def test_an_unreported_datapoint_is_created_for_the_write():
    device = _device()

    datapoint = device.get_or_create_datapoint(
        201, TuyaBLEDataPointType.DT_STRING, "code"
    )

    assert datapoint is not None
    assert datapoint.id == 201
    assert datapoint.value == "code"
    assert device.datapoints[201] is datapoint


def test_a_known_datapoint_is_reused():
    device = _device()
    first = device.get_or_create_datapoint(1, TuyaBLEDataPointType.DT_BOOL, True)

    assert (
        device.get_or_create_datapoint(1, TuyaBLEDataPointType.DT_BOOL, False) is first
    )


def _connecting(protocol, confirms=True, paired=True):
    """A device that says its protocol only once connected, as the real ones do."""
    device = TuyaBLEDevice(None, type("Radio", (), {"address": "AA"})())
    device.sent = []

    async def connect():
        device._protocol_version = protocol
        device._is_paired = paired

    async def send(code, data, response_to, wait):
        device.sent.append((code, bytes(data)))
        return confirms

    device._ensure_connected = connect
    device._send_packet_while_connected = send
    return device


async def _write(device, dp_id, kind, value):
    await device.get_or_create_datapoint(dp_id, kind, value).set_value(value)


async def test_the_first_command_connects_before_choosing_the_format():
    device = _connecting(3)
    await _write(device, 3, TuyaBLEDataPointType.DT_BOOL, True)
    assert device.sent == [(TuyaBLECode.FUN_SENDER_DPS, bytes([3, 1, 1, 1]))]


async def test_a_mode_goes_as_its_number():
    device = _connecting(3)
    await _write(device, 14, TuyaBLEDataPointType.DT_ENUM, 2)
    assert device.sent == [(TuyaBLECode.FUN_SENDER_DPS, bytes([14, 4, 1, 2]))]


async def test_protocol_4_has_a_header_and_longer_lengths():
    device = _connecting(4)
    await _write(device, 3, TuyaBLEDataPointType.DT_BOOL, True)
    assert device.sent == [
        (TuyaBLECode.FUN_SENDER_DPS_V4, pack(">BI", 0, 1) + bytes([3, 1, 0, 1, 1]))
    ]


@pytest.mark.parametrize("trouble", [{"confirms": False}, {"paired": False}])
async def test_a_command_nobody_confirmed_is_an_error(trouble):
    device = _connecting(3, **trouble)
    with pytest.raises(BleakError):
        await _write(device, 3, TuyaBLEDataPointType.DT_BOOL, True)


async def test_a_refused_command_is_an_error():
    device = _device()
    waiting = asyncio.get_running_loop().create_future()
    device._input_expected_responses = {4: waiting}
    device._device_info = None
    device._ble_device = type("Radio", (), {"address": "AA"})()
    device._handle_command_or_response(9, 4, TuyaBLECode.FUN_SENDER_DPS, b"\x01")
    with pytest.raises(TuyaBLEDeviceError):
        await waiting


async def test_a_command_that_failed_does_not_ride_along_with_the_next():
    device = _connecting(3, confirms=False)
    first = device.get_or_create_datapoint(3, TuyaBLEDataPointType.DT_BOOL, True)
    device.datapoints.begin_update()
    await first.set_value(True)
    with pytest.raises(BleakError):
        await device.datapoints.end_update()

    device.sent.clear()
    device.datapoints.begin_update()
    await _write(device, 1, TuyaBLEDataPointType.DT_BOOL, False)
    with pytest.raises(BleakError):
        await device.datapoints.end_update()
    assert device.sent == [(TuyaBLECode.FUN_SENDER_DPS, bytes([1, 1, 1, 0]))]


@pytest.mark.parametrize(
    ("code", "stamp"),
    [
        (TuyaBLECode.FUN_RECEIVE_DP_V4, b""),
        (TuyaBLECode.FUN_RECEIVE_TIME_DP_V4, bytes([1, 0, 0, 0, 9])),
    ],
)
async def test_a_protocol_4_report_is_read(code, stamp):
    device = _connecting(4)
    answers = []

    async def answer(code, data, response_to):
        answers.append((code, bytes(data), response_to))

    device._send_response = answer
    head = pack(">BIBB", 0, 7, 1, 0)
    values = bytes([1, 1, 0, 1, 1]) + bytes([9, 2, 0, 4]) + pack(">i", 60)
    device._handle_command_or_response(12, 0, code, head + stamp + values)
    await asyncio.sleep(0)

    assert {dp.id: dp.value for dp in device.datapoints._datapoints.values()} == {
        1: True,
        9: 60,
    }
    assert answers == [(code, head[:5] + b"\x00", 12)]
