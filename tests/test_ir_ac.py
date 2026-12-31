"""Air conditioner codes written from a learned TCL112 code."""

import base64
import struct
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.components.climate import HVACMode

from custom_components.tuya_selfhost import ir_ac
from custom_components.tuya_selfhost.remote_keys import (
    RemoteAirConditioner,
    RemotePowerSwitch,
)

FIRST = [0x23, 0xCB, 0x26, 0x02, 0x00, 0x40, 0, 0, 0, 0, 0, 0, 0, 0x65]
COOL_20 = [0x23, 0xCB, 0x26, 0x01, 0x00, 0x24, 0x03, 0x0B, 0, 0, 0, 0, 0x80, 0xC7]


def _frame(state, last):
    timings = [3060, 1580]
    for byte in state:
        for bit in range(8):
            timings += [510, 1080 if byte >> bit & 1 else 315]
    return timings + [510, last]


def _code(state):
    timings = _frame(FIRST, 65000) + _frame(state, 0)
    return base64.b64encode(struct.pack(f"<{len(timings)}H", *timings)).decode()


def test_reads_the_state_a_code_carries():
    assert ir_ac.recognize(_code(COOL_20)) == ir_ac.AcState(True, "cool", 20, "auto")


@pytest.mark.parametrize(
    "code", ["", "not base64!", base64.b64encode(b"\x00" * 10).decode()]
)
def test_other_codes_are_not_air_conditioners(code):
    assert ir_ac.recognize(code) is None


def test_a_bad_checksum_is_not_recognized():
    assert ir_ac.recognize(_code([*COOL_20[:13], 0x00])) is None


def test_writes_every_mode_fan_and_temperature():
    template = _code(COOL_20)
    for mode in ir_ac.MODES:
        for fan in ir_ac.FANS:
            for degrees in (16, 23, 31):
                wanted = ir_ac.AcState(True, mode, degrees, fan)
                assert ir_ac.recognize(ir_ac.encode(template, wanted)) == wanted


def test_swing_changes_only_its_bits_and_the_checksum():
    still = ir_ac.AcState(True, "cool", 20, "high")
    swinging = ir_ac.AcState(True, "cool", 20, "high", True)
    codes = [ir_ac.encode(_code(COOL_20), s) for s in (still, swinging)]
    before, after = (ir_ac._state_bytes(ir_ac._timings(c)) for c in codes)
    assert ir_ac.recognize(codes[1]) == swinging
    assert (before[8], after[8]) == (0x05, 0x3D)
    assert after[13] == sum(after[:13]) & 0xFF
    assert before[:8] + before[9:13] == after[:8] + after[9:13]
    assert ir_ac.encode(codes[1], still) == codes[0]


def test_off_keeps_the_rest_of_the_state():
    code = ir_ac.encode(_code(COOL_20), ir_ac.AcState(False, "cool", 22, "high"))
    assert ir_ac.recognize(code) == ir_ac.AcState(False, "cool", 22, "high")


def test_temperature_is_kept_in_range():
    code = ir_ac.encode(_code(COOL_20), ir_ac.AcState(True, "cool", 40, "auto"))
    assert ir_ac.recognize(code).temperature == ir_ac.MAX_TEMP


def test_encode_refuses_other_codes():
    with pytest.raises(ValueError):
        ir_ac.encode("AAAA", ir_ac.AcState(True, "cool", 22, "auto"))


def test_template_prefers_a_powered_on_code():
    off = _code([*COOL_20[:5], 0x20, *COOL_20[6:13], (sum(COOL_20[:13]) - 4) & 0xFF])
    codes = {"off": off, "junk": "AAAA", "on": [_code(COOL_20)]}
    code, state = ir_ac.template_of(codes, [])
    assert state.power and code == codes["on"][0]
    assert ir_ac.template_of({"off": off}, [])[1].power is False
    assert ir_ac.template_of({"junk": "AAAA"}, []) is None


KEYS = "custom_components.tuya_selfhost.remote_keys"


def _ac(power, mode="cool", degrees=20, fan="auto"):
    return ir_ac.encode(_code(COOL_20), ir_ac.AcState(power, mode, degrees, fan))


def _entity():
    control = {"id": "ac_1", "name": "Ar condicionado", "device": "ac"}
    with patch(
        "custom_components.tuya_selfhost.remote_keys._control_device", return_value={}
    ):
        entity = RemoteAirConditioner(
            Mock(entry_id="e1"),
            Mock(),
            "remote.blaster",
            control,
            _code(COOL_20),
            ir_ac.recognize(_code(COOL_20)),
        )
    entity.hass = Mock()
    entity.hass.services.async_call = AsyncMock()
    entity.async_write_ha_state = Mock()
    return entity


def ir_ac_modes():
    return [
        HVACMode.COOL,
        HVACMode.HEAT,
        HVACMode.DRY,
        HVACMode.FAN_ONLY,
        HVACMode.AUTO,
    ]


async def test_settings_from_the_panel_shape_the_modes():
    entity = _entity()
    entity.apply_settings({"modes": ["cool", "dry"], "temp_modes": ["cool", "heat"]})
    assert entity.hvac_modes == [HVACMode.OFF, HVACMode.COOL, HVACMode.DRY]
    # A mode the unit does not have cannot count for temperature.
    assert entity.extra_state_attributes["temp_modes"] == ["cool"]
    entity.async_write_ha_state.assert_called_once()


def _sent(entity):
    data = entity.hass.services.async_call.call_args.args[2]
    assert data["entity_id"] == "remote.blaster"
    assert data["device"] == "ac"
    return ir_ac.recognize(data["command"].removeprefix("b64:"))


async def test_climate_starts_off_with_the_learned_settings():
    entity = _entity()
    assert entity.entity_id == "climate.tuya_remote_ar_condicionado"
    assert entity.hvac_mode == HVACMode.OFF
    assert entity.target_temperature == 20
    assert entity.extra_state_attributes == {
        "tuya_control": "ac_1",
        "last_mode": "cool",
        "temp_modes": ["cool", "heat", "auto"],
    }
    assert entity.hvac_modes == [HVACMode.OFF, *ir_ac_modes()]


async def test_climate_sends_the_whole_state():
    entity = _entity()
    await entity.async_set_hvac_mode(HVACMode.HEAT)
    assert _sent(entity) == ir_ac.AcState(True, "heat", 20, "auto")
    await entity.async_set_temperature(temperature=24)
    assert _sent(entity) == ir_ac.AcState(True, "heat", 24, "auto")
    await entity.async_set_fan_mode("high")
    assert _sent(entity) == ir_ac.AcState(True, "heat", 24, "high")
    await entity.async_turn_off()
    assert _sent(entity) == ir_ac.AcState(False, "heat", 24, "high")
    assert entity.hvac_mode == HVACMode.OFF


async def test_climate_swings_the_vanes_and_keeps_it():
    entity = _entity()
    assert entity.swing_mode == "off"
    await entity.async_set_swing_mode("on")
    entity.hass.services.async_call.assert_not_called()
    await entity.async_turn_on()
    assert _sent(entity) == ir_ac.AcState(True, "cool", 20, "auto", True)
    await entity.async_set_temperature(temperature=18)
    assert _sent(entity).swing is True
    await entity.async_set_swing_mode("off")
    assert _sent(entity) == ir_ac.AcState(True, "cool", 18, "auto")


async def test_turbo_forces_the_fan_and_gives_it_back():
    entity = _entity()
    await entity.async_set_preset_mode("boost")
    entity.hass.services.async_call.assert_not_called()
    await entity.async_set_fan_mode("low")
    await entity.async_turn_on()
    await entity.async_set_preset_mode("boost")
    turbo = ir_ac.AcState(True, "cool", 20, "high", False, True)
    assert _sent(entity) == turbo
    command = entity.hass.services.async_call.call_args.args[2]["command"]
    entity._on_code_sent("remote.blaster", "ac", None, command.removeprefix("b64:"))
    assert (entity.preset_mode, entity.fan_mode) == ("boost", "low")
    await entity.async_set_temperature(temperature=18)
    assert _sent(entity).turbo is True
    await entity.async_set_preset_mode("none")
    assert _sent(entity) == ir_ac.AcState(True, "cool", 18, "low")


@pytest.mark.parametrize("end", ["off", "dry", "fan"])
async def test_turbo_ends_with_the_mode_the_fan_or_the_power(end):
    entity = _entity()
    await entity.async_turn_on()
    await entity.async_set_preset_mode("boost")
    if end == "fan":
        await entity.async_set_fan_mode("medium")
    else:
        await entity.async_set_hvac_mode(HVACMode(end))
    assert _sent(entity).turbo is False
    assert entity.preset_mode == "none"


def test_turbo_changes_only_its_bit_the_fan_and_the_checksum():
    code = ir_ac.encode(
        _code(COOL_20), ir_ac.AcState(True, "cool", 20, "low", turbo=True)
    )
    state = ir_ac._state_bytes(ir_ac._timings(code))
    assert (state[6], state[8]) == (0x23, 0x05)
    assert state[13] == sum(state[:13]) & 0xFF
    assert state[:6] + state[7:8] + state[9:13] == [*COOL_20[:6], 0x0B, *COOL_20[9:13]]


async def test_climate_does_not_switch_on_while_adjusting_off():
    entity = _entity()
    await entity.async_set_temperature(temperature=18)
    await entity.async_set_fan_mode("low")
    entity.hass.services.async_call.assert_not_called()
    await entity.async_turn_on()
    assert _sent(entity) == ir_ac.AcState(True, "cool", 18, "low")
    assert entity.hvac_mode == HVACMode.COOL


async def test_temperature_with_a_mode_switches_to_it():
    entity = _entity()
    await entity.async_set_temperature(temperature=22, hvac_mode=HVACMode.DRY)
    assert _sent(entity) == ir_ac.AcState(True, "dry", 22, "auto")


async def test_restores_the_last_state():
    entity = _entity()
    last = Mock(
        state="off",
        attributes={
            "temperature": 23,
            "fan_mode": "medium",
            "swing_mode": "on",
            "last_mode": "heat",
        },
    )
    with (
        patch.object(
            RemoteAirConditioner, "async_get_last_state", AsyncMock(return_value=last)
        ),
        patch(f"{KEYS}.async_dispatcher_connect"),
    ):
        await entity.async_added_to_hass()
    assert (entity.hvac_mode, entity.target_temperature, entity.fan_mode) == (
        HVACMode.OFF,
        23,
        "medium",
    )
    await entity.async_turn_on()
    assert _sent(entity) == ir_ac.AcState(True, "heat", 23, "medium", True)

    entity = _entity()
    last = Mock(state="dry", attributes={})
    with (
        patch.object(
            RemoteAirConditioner, "async_get_last_state", AsyncMock(return_value=last)
        ),
        patch(f"{KEYS}.async_dispatcher_connect"),
    ):
        await entity.async_added_to_hass()
    assert entity.hvac_mode == HVACMode.DRY


async def test_climate_follows_codes_sent_by_anything_else():
    entity = _entity()
    entity._on_code_sent(
        "remote.blaster", "ac", "frio_24", _ac(True, "cool", 24, "high")
    )
    assert (entity.hvac_mode, entity.target_temperature, entity.fan_mode) == (
        HVACMode.COOL,
        24,
        "high",
    )
    entity._on_code_sent("remote.blaster", "ac", "desligar", _ac(False, "heat"))
    assert entity.hvac_mode == HVACMode.OFF
    assert entity.extra_state_attributes["last_mode"] == "heat"
    assert entity.async_write_ha_state.call_count == 2


@pytest.mark.parametrize(
    ("remote", "device", "code"),
    [
        ("remote.other", "ac", "ON"),
        ("remote.blaster", "tv", "ON"),
        ("remote.blaster", "ac", "AAAA"),
    ],
)
async def test_climate_ignores_other_codes(remote, device, code):
    entity = _entity()
    entity._on_code_sent(remote, device, None, _ac(True) if code == "ON" else code)
    assert entity.hvac_mode == HVACMode.OFF
    entity.async_write_ha_state.assert_not_called()


def _switch():
    control = {"id": "ac_1", "name": "Ar condicionado", "device": "ac"}
    with patch(f"{KEYS}._control_device", return_value={}):
        switch = RemotePowerSwitch(
            Mock(entry_id="e1"),
            Mock(),
            "remote.blaster",
            control,
            {"on": "ligar", "off": "desligar"},
        )
    switch.hass = Mock()
    switch.async_write_ha_state = Mock()
    return switch


def test_power_switch_follows_its_keys_pressed_anywhere():
    switch = _switch()
    switch._on_code_sent("remote.blaster", "ac", "ligar", "WHATEVER")
    assert switch.is_on is True
    switch._on_code_sent("remote.blaster", "ac", "desligar", "WHATEVER")
    assert switch.is_on is False


def test_power_switch_follows_the_power_an_ac_code_carries():
    switch = _switch()
    switch._on_code_sent("remote.blaster", "ac", None, _ac(True, "dry", 22))
    assert switch.is_on is True
    switch._on_code_sent("remote.blaster", "ac", "frio_off", _ac(False))
    assert switch.is_on is False


def test_power_switch_ignores_other_codes():
    switch = _switch()
    switch._on_code_sent("remote.blaster", "tv", "ligar", _ac(True))
    switch._on_code_sent("remote.blaster", "ac", "volume", "AAAA")
    assert switch.is_on is False
    switch.async_write_ha_state.assert_not_called()


async def test_power_switch_restores_its_state():
    switch = _switch()
    with (
        patch.object(
            RemotePowerSwitch,
            "async_get_last_state",
            AsyncMock(return_value=Mock(state="on")),
        ),
        patch(f"{KEYS}.async_dispatcher_connect"),
    ):
        await switch.async_added_to_hass()
    assert switch.is_on is True
