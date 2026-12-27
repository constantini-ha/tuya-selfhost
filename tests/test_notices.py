"""Tests for the notice each automation run gives."""

from unittest.mock import AsyncMock, patch

from homeassistant.components import persistent_notification
from homeassistant.core import Context, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.tuya_selfhost.notices import (
    Notices,
    notice_text,
    step_errors,
)


def _phones(hass, *services):
    calls = []

    async def record(call: ServiceCall):
        calls.append((call.service, dict(call.data)))

    for service in services:
        hass.services.async_register("notify", service, record)
    return calls


def _automation(hass, unique_id, object_id):
    return (
        er.async_get(hass)
        .async_get_or_create(
            "automation", "automation", unique_id, suggested_object_id=object_id
        )
        .entity_id
    )


async def _run(hass, notices, entity_id, outcome):
    with patch.object(Notices, "_outcome", AsyncMock(return_value=outcome)):
        notices._on_run(
            type(
                "Event",
                (),
                {
                    "data": {"entity_id": entity_id, "name": "Lamp at night"},
                    "context": Context(),
                },
            )()
        )
        await hass.async_block_till_done(wait_background_tasks=True)


def test_the_text_says_how_it_went():
    assert notice_text("pt-BR", "finished", None).startswith("Feito às ")
    assert notice_text("es", "error", "Abajur no respondió").startswith(
        "No funcionó a las "
    )
    assert notice_text("en", "error", "Lamp did not answer").endswith(
        ": Lamp did not answer"
    )
    assert notice_text("pt-BR", None, None).startswith("Rodou às ")
    assert notice_text("de", "aborted", None).startswith("Stopped before the end")


async def test_panel_automations_notify_unless_turned_off(hass):
    notices = Notices(hass)
    assert notices.setting("tuya_auto_lamp") == {"on": True, "phones": None}
    assert notices.setting("1778986087558")["on"] is False
    await notices.async_set("tuya_auto_lamp", False, None)
    assert notices.setting("tuya_auto_lamp")["on"] is False


async def test_a_run_notifies_home_assistant_and_every_phone(hass):
    calls = _phones(hass, "mobile_app_iphone", "mobile_app_iphone_ana", "other")
    entity_id = _automation(hass, "tuya_auto_lamp", "lamp")
    notices = Notices(hass)

    await _run(hass, notices, entity_id, ("finished", []))

    shown = persistent_notification._async_get_or_create_notifications(hass)
    notice = shown["tuya_selfhost_tuya_auto_lamp"]
    assert notice["title"] == "Lamp at night"
    assert notice["message"].startswith("Done at ")
    assert sorted(service for service, _ in calls) == [
        "mobile_app_iphone",
        "mobile_app_iphone_ana",
    ]
    assert calls[0][1]["data"]["tag"] == "tuya_selfhost_tuya_auto_lamp"
    assert calls[0][1]["data"]["url"] == "/tuya-selfhost?notifications"


async def test_an_unanswered_command_is_told_in_the_house_language(
    hass, enable_custom_integrations
):
    calls = _phones(hass, "mobile_app_iphone")
    entity_id = _automation(hass, "tuya_auto_fence", "fence")
    hass.config.language = "pt-BR"
    # As the trace records it: in English, without the final period.
    error = (
        "Cerca did not answer. If the Tuya app is open on a phone at home, "
        "close it and try again"
    )

    await _run(hass, Notices(hass), entity_id, ("error", [error]))
    assert "Cerca não respondeu." in calls[-1][1]["message"]
    assert "did not answer" not in calls[-1][1]["message"]

    await _run(hass, Notices(hass), entity_id, ("error", ["Entity not found"]))
    assert calls[-1][1]["message"].endswith(": Entity not found")


async def test_only_the_chosen_phones_get_it(hass):
    calls = _phones(hass, "mobile_app_iphone", "mobile_app_iphone_ana")
    entity_id = _automation(hass, "tuya_auto_lamp", "lamp")
    notices = Notices(hass)
    await notices.async_set(
        "tuya_auto_lamp", True, ["mobile_app_iphone", "mobile_app_gone"]
    )

    await _run(hass, notices, entity_id, ("error", ["Abajur não respondeu."]))

    assert [service for service, _ in calls] == ["mobile_app_iphone"]
    assert "Abajur não respondeu." in calls[0][1]["message"]


async def test_quiet_when_off_or_replaced_by_a_newer_run(hass):
    calls = _phones(hass, "mobile_app_iphone")
    other = _automation(hass, "1778986087558", "garage")
    lamp = _automation(hass, "tuya_auto_lamp", "lamp")
    notices = Notices(hass)

    await _run(hass, notices, other, ("finished", []))
    await _run(hass, notices, lamp, ("cancelled", []))

    assert calls == []
    assert persistent_notification._async_get_or_create_notifications(hass) == {}


async def test_the_outcome_comes_from_the_trace_once_it_stops(hass):
    notices = Notices(hass)
    context = Context()
    runs = iter(
        [
            {"state": "running"},
            {
                "state": "stopped",
                "script_execution": "error",
                "error": "Abajur não respondeu.",
            },
        ]
    )
    with (
        patch(
            "homeassistant.components.trace.util.async_list_contexts",
            AsyncMock(return_value={context.id: {"run_id": "r1"}}),
        ),
        patch(
            "homeassistant.components.trace.util.async_get_trace",
            AsyncMock(side_effect=lambda *_: next(runs)),
        ),
        patch("custom_components.tuya_selfhost.notices.asyncio.sleep", AsyncMock()),
    ):
        assert await notices._outcome("tuya_auto_lamp", context.id) == (
            "error",
            ["Abajur não respondeu."],
        )


async def test_without_a_trace_it_only_says_it_ran(hass):
    notices = Notices(hass)
    with (
        patch(
            "homeassistant.components.trace.util.async_list_contexts",
            AsyncMock(return_value={}),
        ),
        patch(
            "custom_components.tuya_selfhost.notices.asyncio.sleep", AsyncMock()
        ) as sleep,
    ):
        assert await notices._outcome("tuya_auto_lamp", "ctx") == (None, [])
    assert sleep.await_count == 6


def test_a_step_tried_again_counts_by_its_last_try():
    trace = {
        "trace": {
            "trigger/0": [{}],
            "action/0/repeat/sequence/0": [{"error": "Lamp did not answer"}, {}],
            "action/1": [{"error": "Pump did not answer"}],
            "action/2/if/condition/0": [{"error": "unknown entity"}],
            "action/3": [{"error": "Pump did not answer"}],
        }
    }
    assert step_errors(trace) == ["Pump did not answer"]


async def _automation_run(hass, actions):
    """A real automation, from the trigger to the notice."""
    calls = _phones(hass, "mobile_app_iphone")
    notices = Notices(hass)
    await notices.async_start()
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "id": "tuya_auto_night",
                "alias": "Night",
                "triggers": {"trigger": "event", "event_type": "go"},
                "actions": actions,
            }
        },
    )
    hass.bus.async_fire("go")
    await hass.async_block_till_done(wait_background_tasks=True)
    notices.async_stop()
    return calls[-1][1]["message"]


async def test_one_silent_device_does_not_hold_back_the_others(hass):
    reached = []

    async def turn_off(call: ServiceCall):
        if call.data["entity_id"] == ["switch.pump"]:
            raise HomeAssistantError("Pump did not answer")
        reached.extend(call.data["entity_id"])

    hass.services.async_register("switch", "turn_off", turn_off)
    steps = [
        {
            "action": "switch.turn_off",
            "target": {"entity_id": [entity_id]},
            "continue_on_error": True,
        }
        for entity_id in ("switch.pump", "switch.lamp")
    ]

    message = await _automation_run(hass, steps)

    assert reached == ["switch.lamp"]
    assert "Did not work at" in message
    assert "Pump did not answer" in message


async def test_a_device_home_assistant_skipped_is_not_reported_as_done(hass):
    hass.states.async_set("switch.pump", "unavailable", {"friendly_name": "Pump"})
    hass.states.async_set("switch.lamp", "on", {"friendly_name": "Lamp"})
    hass.states.async_set("switch.fence", "unknown", {"friendly_name": "Fence"})
    hass.services.async_register("switch", "turn_off", AsyncMock())

    message = await _automation_run(
        hass,
        [
            {
                "action": "switch.turn_off",
                "target": {"entity_id": ["switch.pump", "switch.lamp", "switch.fence"]},
            }
        ],
    )

    assert message.endswith("but was offline: Pump.")
