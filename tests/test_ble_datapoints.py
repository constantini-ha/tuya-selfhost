"""A command over Bluetooth to a datapoint the device has not reported yet."""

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
