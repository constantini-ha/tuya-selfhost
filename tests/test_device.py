import asyncio
import logging
from time import time

import pytest

# from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, EVENT_HOMEASSISTANT_STOP
from custom_components.tuya_selfhost.const import CONF_DEVICE_ID, DOMAIN
from custom_components.tuya_selfhost.device import TuyaLocalDevice, async_delete_device

from .const import EUROM_600_HEATER_PAYLOAD


@pytest.fixture
def mock_api(mocker):
    mock = mocker.patch("tinytuya.Device")
    mock.parent = None
    yield mock


@pytest.fixture
def patched_hass(hass, mocker):
    hass.is_running = True
    hass.is_stopping = False
    hass.data = {"tuya_selfhost": {}}

    async def job(func, *args):
        print(f"{args}")
        return func(*args)

    mocker.patch.object(hass, "async_add_executor_job", side_effect=job)
    mocker.patch.object(hass, "async_create_task")
    return hass


@pytest.fixture
def subject(patched_hass, mock_api, mocker):
    subject = TuyaLocalDevice(
        "Some name",
        "some_dev_id",
        "some.ip.address",
        "some_local_key",
        "auto",
        None,
        patched_hass,
    )
    # For most tests we want the protocol working
    subject._api_protocol_version_index = 0
    subject._api_protocol_working = True
    subject._protocol_configured = "auto"
    return subject


def test_name(subject):
    """Returns the name given at instantiation."""
    assert subject.name == "Some name"


def test_unique_id(subject, mock_api):
    """Returns the unique ID presented by the API class."""
    assert subject.unique_id is mock_api().id


def test_device_info(subject, mock_api):
    """Returns generic info plus the unique ID for categorisation."""
    assert subject.device_info == {
        "identifiers": {("tuya_selfhost", mock_api().id)},
        "name": "Some name",
        "manufacturer": "Tuya",
    }


@pytest.mark.asyncio
async def test_delete_keeps_device_entry_when_stop_fails(hass, mocker):
    """Device cache should not be removed before stop succeeds."""
    device = mocker.MagicMock()
    device.async_stop = mocker.AsyncMock(side_effect=RuntimeError("stop failed"))
    hass.data[DOMAIN] = {
        "deviceid": {
            "device": device,
            "tuyadevice": mocker.MagicMock(),
            "tuyadevicelock": mocker.MagicMock(),
        }
    }

    with pytest.raises(RuntimeError, match="stop failed"):
        await async_delete_device(hass, {CONF_DEVICE_ID: "deviceid"})

    assert hass.data[DOMAIN]["deviceid"]["device"] is device


def test_has_returned_state(subject):
    """Returns True if the device has returned its state."""
    subject._cached_state = EUROM_600_HEATER_PAYLOAD
    assert subject.has_returned_state

    subject._cached_state = {"updated_at": 0}
    assert not subject.has_returned_state


@pytest.mark.asyncio
async def test_refreshes_state_if_no_cached_state_exists(subject, mocker):
    subject._cached_state = {}
    subject.async_refresh = mocker.AsyncMock()

    await subject.async_inferred_type()

    subject.async_refresh.assert_awaited()


@pytest.mark.asyncio
async def test_detection_returns_none_when_device_type_not_detected(subject):
    subject._cached_state = {"192": False, "updated_at": time()}
    assert await subject.async_inferred_type() is None


@pytest.mark.asyncio
async def test_refresh_retries_up_to_eleven_times(subject, mock_api):
    subject._api_protocol_working = False
    mock_api().status.side_effect = [
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        {"dps": {"1": False}},
    ]

    await subject.async_refresh()

    assert mock_api().status.call_count == 11
    assert subject._cached_state["1"] is False


@pytest.mark.asyncio
async def test_refresh_clears_cache_after_allowed_failures(subject, mock_api):
    subject._cached_state = {"1": True}
    subject._pending_updates = {
        "1": {"value": False, "updated_at": time(), "sent": True}
    }
    mock_api().status.side_effect = [
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
    ]

    await subject.async_refresh()

    assert mock_api().status.call_count == 3
    assert subject._cached_state == {"updated_at": 0}
    assert subject._pending_updates == {}


@pytest.mark.asyncio
async def test_api_protocol_version_is_rotated_with_each_failure(
    subject, mock_api, mocker
):
    subject._api_protocol_version_index = None
    subject._api_protocol_working = False
    mock_api().status.side_effect = [
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
    ]
    await subject.async_refresh()

    mock_api().set_version.assert_has_calls(
        [
            mocker.call(3.3),
            mocker.call(3.1),
            mocker.call(3.2),
            mocker.call(3.4),
            mocker.call(3.5),
            mocker.call(3.3),
            mocker.call(3.4),
            mocker.call(3.5),
            mocker.call(3.3),
            mocker.call(3.1),
            mocker.call(3.2),
            mocker.call(3.4),
            mocker.call(3.5),
            mocker.call(3.3),
            mocker.call(3.4),
            mocker.call(3.5),
            mocker.call(3.3),
            mocker.call(3.1),
        ]
    )


@pytest.mark.asyncio
async def test_api_protocol_version_is_stable_once_successful(
    subject, mock_api, mocker
):
    subject._api_protocol_version_index = None
    subject._api_protocol_working = False
    mock_api().status.side_effect = [
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        {"dps": {"1": False}},
        {"dps": {"1": False}},
        Exception("Error"),
        Exception("Error"),
        {"dps": {"1": False}},
    ]

    await subject.async_refresh()
    assert subject._api_protocol_version_index == 3
    assert subject._api_protocol_working
    await subject.async_refresh()
    assert subject._api_protocol_version_index == 3
    await subject.async_refresh()
    assert subject._api_protocol_version_index == 3

    mock_api().set_version.assert_has_calls(
        [
            mocker.call(3.1),
            mocker.call(3.2),
            mocker.call(3.4),
        ]
    )


@pytest.mark.asyncio
async def test_api_protocol_version_is_not_rotated_when_not_auto(subject, mock_api):
    # Set up preconditions for the test

    subject._protocol_configured = 3.4
    subject._api_protocol_version_index = None
    subject._api_protocol_working = False
    mock_api().status.side_effect = [
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        {"dps": {"1": False}},
        {"dps": {"1": False}},
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        Exception("Error"),
        {"dps": {"1": False}},
    ]
    await subject._rotate_api_protocol_version()
    mock_api().set_version.assert_called_once_with(3.4)
    mock_api().set_version.reset_mock()

    await subject.async_refresh()
    assert subject._api_protocol_version_index == 3
    await subject.async_refresh()
    assert subject._api_protocol_version_index == 3
    await subject.async_refresh()
    assert subject._api_protocol_version_index == 3


def test_reset_cached_state_clears_cached_state_and_pending_updates(subject):
    subject._cached_state = {"1": True, "updated_at": time()}
    subject._pending_updates = {
        "1": {"value": False, "updated_at": time(), "sent": True}
    }

    subject._reset_cached_state()

    assert subject._cached_state == {"updated_at": 0}
    assert subject._pending_updates == {}


def test_get_property_returns_value_from_cached_state(subject):
    subject._cached_state = {"1": True}
    assert subject.get_property("1") is True


def test_get_property_returns_pending_update_value(subject):
    subject._pending_updates = {
        "1": {"value": False, "updated_at": time() - 4, "sent": True}
    }
    assert subject.get_property("1") is False


def test_pending_update_value_overrides_cached_value(subject):
    subject._cached_state = {"1": True}
    subject._pending_updates = {
        "1": {"value": False, "updated_at": time() - 4, "sent": True}
    }

    assert subject.get_property("1") is False


def test_expired_pending_update_value_does_not_override_cached_value(subject):
    subject._cached_state = {"1": True}
    subject._pending_updates = {
        "1": {"value": False, "updated_at": time() - 5, "sent": True}
    }

    assert subject.get_property("1") is True


def test_get_property_returns_none_when_value_does_not_exist(subject):
    subject._cached_state = {"1": True}
    assert subject.get_property("2") is None


@pytest.mark.asyncio
async def test_async_set_property_sends_to_api(subject, mock_api):
    await subject.async_set_property("1", False)

    mock_api().set_multiple_values.assert_called_once()


async def test_command_that_never_arrives_is_reported(subject, mock_api, mocker):
    from homeassistant.exceptions import HomeAssistantError

    subject._protocol_configured = 3.4
    sleep = mocker.patch(
        "custom_components.tuya_selfhost.device.asyncio.sleep", new=mocker.AsyncMock()
    )
    mock_api().set_multiple_values.side_effect = Exception("Unable to Connect")
    with pytest.raises(HomeAssistantError) as err:
        await subject.async_set_property("1", True)
    assert err.value.translation_key == "not_answering"
    assert err.value.translation_placeholders == {"name": "Some name"}
    assert mock_api().set_multiple_values.call_count == 3
    assert [c.args[0] for c in sleep.await_args_list if c.args[0] >= 1] == [1, 2]


async def test_command_after_a_busy_moment_still_arrives(subject, mock_api, mocker):
    subject._protocol_configured = 3.4
    mocker.patch(
        "custom_components.tuya_selfhost.device.asyncio.sleep", new=mocker.AsyncMock()
    )
    mock_api().set_multiple_values.side_effect = [Exception("Unable to Connect"), None]
    await subject.async_set_property("1", True)
    assert mock_api().set_multiple_values.call_count == 2
    assert subject.get_property("1") is True


@pytest.mark.asyncio
async def test_set_property_immediately_stores_pending_updates(subject):
    subject._cached_state = {"1": True}
    await subject.async_set_property("1", False)
    assert not subject.get_property("1")


@pytest.mark.asyncio
async def test_set_properties_takes_no_action_when_nothing_provided(subject, mocker):
    mock = mocker.patch("asyncio.sleep")
    await subject.async_set_properties({})
    mock.assert_not_called()


def test_anticipate_property_value_updates_cached_state(subject):
    subject._cached_state = {"1": True}
    subject.anticipate_property_value("1", False)
    assert subject._cached_state["1"] is False


def test_get_key_for_value_returns_key_from_object_matching_value(subject):
    obj = {"key1": "value1", "key2": "value2"}

    assert TuyaLocalDevice.get_key_for_value(obj, "value1") == "key1"
    assert TuyaLocalDevice.get_key_for_value(obj, "value2") == "key2"


def test_get_key_for_value_returns_fallback_when_value_not_found(subject):
    obj = {"key1": "value1", "key2": "value2"}
    assert TuyaLocalDevice.get_key_for_value(obj, "value3", fallback="fb") == "fb"


def test_refresh_cached_state(subject, mock_api):
    # set up preconditions
    mock_api().status.return_value = {"dps": {"1": "CHANGED"}}
    subject._cached_state = {"1": "UNCHANGED", "updated_at": 123}

    # call the function under test
    subject._refresh_cached_state()

    # Did it call the API as expected?
    mock_api().status.assert_called_once()
    # Did it update the cached state?
    assert subject._cached_state == {"1": "CHANGED"} | subject._cached_state
    # Did it update the timestamp on the cached state?
    assert subject._cached_state["updated_at"] == pytest.approx(time(), abs=2)


def test_set_values(subject, mock_api):
    # set up preconditions
    subject._pending_updates = {
        "1": {"value": "sample", "updated_at": time() - 2, "sent": False},
    }

    # call the function under test
    subject._set_values({"1": "sample"})

    # did it send what it was asked?
    mock_api().set_multiple_values.assert_called_once_with({"1": "sample"}, nowait=True)
    # did it mark the pending updates as sent?
    assert subject._pending_updates["1"]["sent"]
    # did it update the time on the pending updates?
    assert subject._pending_updates["1"]["updated_at"] == pytest.approx(time(), abs=2)
    # did it lock and unlock when sending
    # subject._lock.acquire.assert_called_once()
    # subject._lock.release.assert_called_once()


def test_pending_updates_cleared_on_receipt(subject):
    # Set up the preconditions
    now = time()
    subject._pending_updates = {
        "1": {"value": True, "updated_at": now, "sent": True},
        "2": {"value": True, "updated_at": now, "sent": False},  # unsent
        "3": {"value": True, "updated_at": now, "sent": True},  # unmatched
        "4": {"value": True, "updated_at": now, "sent": True},  # not received
    }
    subject._remove_properties_from_pending_updates({"1": True, "2": True, "3": False})
    assert subject._pending_updates == {
        "2": {"value": True, "updated_at": now, "sent": False},
        "3": {"value": True, "updated_at": now, "sent": True},
        "4": {"value": True, "updated_at": now, "sent": True},
    }


def test_actually_start(subject, mocker, patched_hass):
    # Set up the preconditions
    mocker.patch.object(subject, "receive_loop", return_value="LOOP")
    mocker.patch.object(subject, "_refresh_task", new=mocker.AsyncMock)
    subject._running = False
    mocker.patch.object(patched_hass, "async_create_task")
    # patched_hass.async_create_task = mocker.MagicMock()
    # patched_hass.bus.async_listen_once = mocker.AsyncMock()
    # patched_hass.bus.async_listen_once.return_value = "LISTENER"
    # run the function under test
    subject.actually_start()

    # did it register a listener for EVENT_HOMEASSISTANT_STOP?
    # patched_hass.bus.async_listen_once.assert_called_once_with(
    #     EVENT_HOMEASSISTANT_STOP, subject.async_stop
    # )
    # assert subject._shutdown_listener == "LISTENER"
    # did it set the running flag?
    assert subject._running
    # did it schedule the loop?
    # task.assert_called_once()


def test_start_starts_when_ha_running(subject, patched_hass, mocker):
    # Set up preconditions
    patched_hass.is_running = True
    listener = mocker.MagicMock()
    subject._startup_listener = listener
    subject.actually_start = mocker.MagicMock()

    # Call the function under test
    subject.start()

    # Did it actually start?
    subject.actually_start.assert_called_once()
    # Did it cancel the startup listener?
    assert subject._startup_listener is None
    listener.assert_called_once()


def test_start_schedules_for_later_when_ha_starting(subject, patched_hass, mocker):
    # Set up preconditions
    patched_hass.is_running = False
    subject.actually_start = mocker.MagicMock()

    # Call the function under test
    subject.start()

    # Did it avoid actually starting?
    subject.actually_start.assert_not_called()
    # Did it register a listener?
    # assert subject._startup_listener == "LISTENER"
    # patched_hass.bus.async_listen_once.assert_called_once_with(
    #     EVENT_HOMEASSISTANT_STARTED, subject.actually_start
    # )


def test_start_does_nothing_when_ha_stopping(subject, patched_hass, mocker):
    # Set up preconditions
    patched_hass.is_running = True
    patched_hass.is_stopping = True
    subject.actually_start = mocker.MagicMock()

    # Call the function under test
    subject.start()

    # Did it avoid actually starting?
    subject.actually_start.assert_not_called()
    # Did it avoid registering a listener?
    # patched_hass.bus.async_listen_once.assert_not_called()
    assert subject._startup_listener is None


@pytest.mark.asyncio
async def test_async_stop(subject, mocker):
    # Set up preconditions
    listener = mocker.MagicMock()
    subject._refresh_task = None
    subject._shutdown_listener = listener
    subject._children = [1, 2, 3]

    # Call the function under test
    await subject.async_stop()

    # Shutdown listener doesn't get cancelled as HA does that
    listener.assert_not_called()
    # Were the child entities cleared?
    assert subject._children == []
    # Did it wait for the refresh task to finish then clear it?
    # This doesn't work because AsyncMock only mocks awaitable method calls
    # but we want an awaitable object
    # refresh.assert_awaited_once()
    assert subject._refresh_task is None


@pytest.mark.asyncio
async def test_async_stop_when_not_running(subject):
    # Set up preconditions
    _refresh_task = None
    subject._shutdown_listener = None
    subject._children = []

    # Call the function under test
    await subject.async_stop()

    # Was the shutdown listener left empty?
    assert subject._shutdown_listener is None
    # Were the child entities cleared?
    assert subject._children == []
    # Was the refresh task left empty?
    assert subject._refresh_task is None


def test_register_first_entity_ha_running(subject, mocker):
    # Set up preconditions
    subject._children = []
    subject._running = False
    subject._startup_listener = None
    subject.start = mocker.MagicMock()
    entity = mocker.AsyncMock()
    entity._config = mocker.MagicMock()
    entity._config.dps.return_value = []
    # despite the name, the below HA function is not async and does not need to be awaited
    entity.async_schedule_update_ha_state = mocker.MagicMock()

    # Call the function under test
    subject.register_entity(entity)

    # Was the entity added to the list?
    assert subject._children == [entity]

    # Did we start the loop?
    subject.start.assert_called_once()


def test_register_subsequent_entity_ha_running(subject, mocker):
    # Set up preconditions
    first = mocker.AsyncMock()
    second = mocker.AsyncMock()
    second._config = mocker.MagicMock()
    second._config.dps.return_value = []
    subject._children = [first]
    subject._running = True

    subject._startup_listener = None
    subject.start = mocker.MagicMock()

    # Call the function under test
    subject.register_entity(second)

    # Was the entity added to the list?
    assert set(subject._children) == set([first, second])

    # Did we avoid restarting the loop?
    subject.start.assert_not_called()


def test_register_subsequent_entity_ha_starting(subject, mocker):
    # Set up preconditions
    first = mocker.AsyncMock()
    second = mocker.AsyncMock()
    second._config = mocker.MagicMock()
    second._config.dps.return_value = []
    subject._children = [first]
    subject._running = False
    subject._startup_listener = mocker.MagicMock()
    subject.start = mocker.MagicMock()

    # Call the function under test
    subject.register_entity(second)

    # Was the entity added to the list?
    assert set(subject._children) == set([first, second])
    # Did we avoid restarting the loop?
    subject.start.assert_not_called()


@pytest.mark.asyncio
async def test_unregister_one_of_many_entities(subject, mocker):
    # Set up preconditions
    subject._children = ["First", "Second"]
    subject.async_stop = mocker.AsyncMock()

    # Call the function under test
    await subject.async_unregister_entity("First")

    # Was the entity removed from the list?
    assert set(subject._children) == set(["Second"])
    # Is the loop still running?
    subject.async_stop.assert_not_called()


@pytest.mark.asyncio
async def test_unregister_last_entity(subject, mocker):
    # Set up preconditions
    subject._children = ["Last"]
    subject.async_stop = mocker.AsyncMock()

    # Call the function under test
    await subject.async_unregister_entity("Last")

    # Was the entity removed from the list?
    assert subject._children == []
    # Was the loop stopped?
    subject.async_stop.assert_called_once()


@pytest.mark.asyncio
async def test_async_receive(subject, mock_api, mocker):
    # Set up preconditions
    mock_api().status.return_value = {"dps": {"1": "INIT", "2": 2}}
    mock_api().receive.return_value = {"1": "UPDATED"}
    subject._running = True
    subject._cached_state = {"updated_at": 0}
    # Call the function under test
    print("starting test loop...")
    loop = subject.async_receive()
    print("getting first iteration...")
    result = await loop.__anext__()

    # Check that the loop was started, but without persistent connection
    # since there was no state returned yet and it might need to negotiate
    # version.
    mock_api().set_socketPersistent.assert_called_once_with(False)
    # Check that a full poll was done
    mock_api().status.assert_called_once()
    assert result == {"1": "INIT", "2": 2, "full_poll": True}
    # Prepare for next round
    subject._cached_state = subject._cached_state | result
    mock_api().status.reset_mock()
    mock_api().set_socketPersistent.reset_mock()
    print("getting second iteration...")
    result = await loop.__anext__()
    # Check that the connection was made persistent now that data has been
    # returned
    mock_api().set_socketPersistent.assert_called_once_with(True)
    mock_api().status.reset_mock()
    # Wait long enough to force a heartbeat poll on the next iteration
    subject._cached_state = subject._cached_state | {"updated_at": time()}
    await asyncio.sleep(10.1)
    print("getting third iteration...")
    # Call the function under test
    result = await loop.__anext__()

    # Check that a heartbeat poll was done
    mock_api().status.assert_not_called()
    mock_api().heartbeat.assert_called_once()
    mock_api().receive.assert_called_once()
    assert result == {"1": "UPDATED", "full_poll": False}
    # Prepare for next iteration
    subject._running = False
    mock_api().set_socketPersistent.reset_mock()

    # Call the function under test
    print("getting last iteration...")
    try:
        result = await loop.__anext__()
        pytest.fail("Should have raised an exception to quit the loop")
    # Check that the loop terminated
    except StopAsyncIteration:
        pass
    mock_api().set_socketPersistent.assert_called_once_with(False)


def test_should_poll(subject):
    subject._cached_state = {"1": "sample", "updated_at": time()}
    subject._poll_only = False
    subject._temporary_poll = False

    # Test temporary poll via pause/resume
    assert not subject.should_poll
    subject.pause()
    assert subject.should_poll
    subject.resume()
    assert not subject.should_poll

    # Test configured polling
    subject._poll_only = True
    assert subject.should_poll
    subject._poll_only = False

    # Test initial polling
    subject._cached_state = {}
    assert subject.should_poll


@pytest.mark.asyncio
async def test_refresh_error_reports_device_error_code(subject, mock_api, caplog):
    """The error code and message returned by the device are logged."""
    subject._api_protocol_working = False
    subject._protocol_configured = "3.3"
    mock_api().status.return_value = {
        "Error": "Check device key or version",
        "Err": "914",
        "Payload": None,
    }

    with caplog.at_level(logging.ERROR):
        await subject.async_refresh()

    assert "914" in caplog.text
    assert "Check device key or version" in caplog.text
    # 914 is ambiguous, so the possible causes are spelled out
    assert "power cycled" in caplog.text


@pytest.mark.asyncio
async def test_refresh_error_without_error_code_is_unchanged(subject, mock_api, caplog):
    """A failure that is not a device error logs the bare message."""
    subject._api_protocol_working = False
    subject._protocol_configured = "3.3"
    mock_api().status.side_effect = Exception("connection refused")

    with caplog.at_level(logging.ERROR):
        await subject.async_refresh()

    assert "Failed to refresh device state for Some name." in caplog.text
    assert "Device reported error" not in caplog.text


@pytest.mark.asyncio
async def test_refresh_error_914_stays_quiet_when_rotating_protocols(
    subject, mock_api, caplog
):
    """914 is expected while auto-detecting, so it must not log at error."""
    subject._api_protocol_working = False
    subject._protocol_configured = "auto"
    mock_api().status.return_value = {
        "Error": "Check device key or version",
        "Err": "914",
        "Payload": None,
    }

    with caplog.at_level(logging.ERROR):
        await subject.async_refresh()

    assert caplog.text == ""


def test_a_reserve_learned_earlier_is_there_from_the_start(
    patched_hass, mock_api, mocker
):
    patched_hass.data["tuya_selfhost_radios"] = mocker.MagicMock(
        reserves={"some_dev_id": "AA:00:00:00:00:02"}
    )
    transport = mocker.patch("custom_components.tuya_selfhost.device._ble_transport")
    device = TuyaLocalDevice(
        "Fence", "some_dev_id", "10.0.0.4", "some_local_key", "auto", None, patched_hass
    )
    assert device.has_reserve
    assert transport.call_args.args[-1] == "AA:00:00:00:00:02"


async def test_a_radio_heard_later_carries_the_command_wifi_lost(
    subject, mock_api, mocker
):
    mocker.patch(
        "custom_components.tuya_selfhost.device.asyncio.sleep", new=mocker.AsyncMock()
    )
    reserve = mocker.MagicMock()
    mocker.patch(
        "custom_components.tuya_selfhost.device._ble_transport", return_value=reserve
    )
    subject._protocol_configured = 3.4
    subject._new_reserve = lambda address: reserve
    assert not subject.has_reserve

    subject.attach_reserve("AA:00:00:00:00:02")
    mock_api().set_multiple_values.side_effect = Exception("Unable to Connect")
    await subject.async_set_property("1", True)

    reserve.set_multiple_values.assert_called_once_with({"1": True}, nowait=True)
    reserve.close.assert_called_once()
    assert subject.get_property("1") is True


@pytest.mark.asyncio
@pytest.mark.parametrize("persist", [True, False])
async def test_retry_keeps_connection_mode(subject, mock_api, mocker, persist):
    """A read that fails once and then works must not leave the device without its open connection."""
    api = mock_api()
    api.parent = None
    api.socketPersistent = persist
    api.set_socketPersistent.side_effect = lambda value: setattr(api, "socketPersistent", value)
    api.status.side_effect = [{"Err": "905", "Error": "unreachable"}, {"dps": {"1": True}}]
    mocker.patch("custom_components.tuya_selfhost.device.asyncio.sleep")

    result = await subject._retry_on_failed_connection(lambda: api.status(), "failed")

    assert result == {"dps": {"1": True}}
    assert mocker.call(False) in api.set_socketPersistent.call_args_list
    assert api.socketPersistent is persist


def _fence_at(hass, mocker, address):
    """A fence whose saved address may belong to somebody else by now."""
    api = mocker.MagicMock(address=address, socketPersistent=False)
    api.parent = None
    mocker.patch("tinytuya.Device", return_value=api)
    device = TuyaLocalDevice(
        "Fence", "fence_id", address, "some_local_key", 3.4, None, hass
    )
    return device, api


def _neighbour(mocker, address, answering=True):
    other = mocker.MagicMock(is_responding=answering)
    other._api.parent = None
    other._api.address = address
    return {"device": other}


async def test_a_refused_device_is_not_reported_as_done(patched_hass, mocker):
    """The send itself reports nothing, so the read before it has to."""
    from homeassistant.exceptions import HomeAssistantError

    mocker.patch(
        "custom_components.tuya_selfhost.device.asyncio.sleep", new=mocker.AsyncMock()
    )
    device, api = _fence_at(patched_hass, mocker, "10.0.0.2")
    api.status.return_value = {"Err": "914", "Error": "Check device key or version"}
    api.set_multiple_values.return_value = None

    with pytest.raises(HomeAssistantError) as err:
        await device.async_set_property("3", True)

    assert err.value.translation_key == "not_answering"
    api.set_multiple_values.assert_not_called()
    assert device.get_property("3") is None


@pytest.mark.parametrize(
    "answer", [{"dps": {"3": False}}, None, {"Err": "900", "Error": "no data"}]
)
async def test_a_device_that_is_back_gets_the_command(patched_hass, mocker, answer):
    device, api = _fence_at(patched_hass, mocker, "10.0.0.2")
    api.status.return_value = answer
    api.set_multiple_values.return_value = None

    await device.async_set_property("3", True)

    api.set_multiple_values.assert_called_once_with({"3": True}, nowait=True)


async def test_a_device_that_answers_is_not_read_before_each_command(
    patched_hass, mocker
):
    device, api = _fence_at(patched_hass, mocker, "10.0.0.2")
    device._cached_state["updated_at"] = time()
    api.set_multiple_values.return_value = None

    await device.async_set_property("3", True)

    api.status.assert_not_called()
    api.set_multiple_values.assert_called_once()


async def test_the_check_waits_for_the_receive_loop(patched_hass, mocker):
    device, api = _fence_at(patched_hass, mocker, "10.0.0.2")
    api.status.return_value = {"dps": {}}
    api.set_multiple_values.return_value = None
    await device._api_lock.acquire()
    command = asyncio.ensure_future(device.async_set_property("3", True))
    await asyncio.sleep(0.05)
    api.status.assert_not_called()
    api.set_multiple_values.assert_not_called()

    device._api_lock.release()
    await command
    api.set_multiple_values.assert_called_once()


async def test_a_command_never_goes_to_the_device_that_took_the_address(
    patched_hass, mocker
):
    from homeassistant.exceptions import HomeAssistantError

    device, api = _fence_at(patched_hass, mocker, "10.0.0.2")
    patched_hass.data["tuya_selfhost"]["entrance"] = _neighbour(mocker, "10.0.0.2")

    with pytest.raises(HomeAssistantError):
        await device.async_set_property("4", True)
    api.set_multiple_values.assert_not_called()
    api.status.assert_not_called()
    assert device._get_unsent_properties() == {}

    reserve = mocker.MagicMock()
    device._api_standby = reserve
    await device.async_set_property("3", True)
    reserve.set_multiple_values.assert_called_once_with({"3": True}, nowait=True)
    api.set_multiple_values.assert_not_called()


async def test_the_address_is_only_taken_by_a_working_neighbour(patched_hass, mocker):
    device, _ = _fence_at(patched_hass, mocker, "10.0.0.2")
    domain = patched_hass.data["tuya_selfhost"]
    domain["discovery"] = object()
    assert not device._address_taken
    domain["entrance"] = _neighbour(mocker, "10.0.0.9")
    assert not device._address_taken
    domain["entrance"] = _neighbour(mocker, "10.0.0.2", answering=False)
    assert not device._address_taken
    domain["entrance"] = _neighbour(mocker, "10.0.0.2")
    assert device._address_taken
    device._cached_state["updated_at"] = time()
    assert not device._address_taken


async def test_the_loop_leaves_a_taken_address_alone(patched_hass, mocker):
    device, api = _fence_at(patched_hass, mocker, "10.0.0.2")
    patched_hass.data["tuya_selfhost"]["entrance"] = _neighbour(mocker, "10.0.0.2")
    waits = []

    async def sleep(seconds):
        waits.append(seconds)
        device._running = len(waits) < 3

    mocker.patch("custom_components.tuya_selfhost.device.asyncio.sleep", new=sleep)
    device._running = True
    await device.receive_loop()

    assert waits == [5, 5, 5]
    api.status.assert_not_called()
    api.receive.assert_not_called()


@pytest.fixture
def off_wifi(patched_hass, mocker):
    """Any device whose Wi-Fi stopped answering a while ago, with its radio nearby."""
    mocker.patch(
        "custom_components.tuya_selfhost.device.asyncio.sleep", new=mocker.AsyncMock()
    )
    device, api = _fence_at(patched_hass, mocker, "10.0.0.2")
    api.status.return_value = {"Err": "905", "Error": "Network Error"}
    api.set_multiple_values.return_value = {"Err": "905", "Error": "Network Error"}
    reserve = mocker.MagicMock(in_range=True)
    reserve.set_multiple_values.side_effect = lambda dps, nowait: {
        "dps": {"1": False, **dps}
    }
    reserve.status.return_value = {"dps": {"1": False, "3": True}}
    device._api_standby = reserve
    device._silent_since = time() - 61
    return device, api, reserve


async def test_bluetooth_goes_first_once_wifi_is_known_to_be_gone(off_wifi):
    device, api, reserve = off_wifi
    await device.async_set_property("3", True)
    reserve.set_multiple_values.assert_called_once_with({"3": True}, nowait=True)
    api.set_multiple_values.assert_not_called()

    # The state stays through failed Wi-Fi polls, and so does the way in.
    await device._retry_on_failed_connection(lambda: api.status(), "poll")
    assert device.get_property("3") is True
    assert device.get_property("1") is False
    assert device.has_returned_state
    assert device.should_poll and not device.is_responding
    await device.async_set_property("3", False)
    api.set_multiple_values.assert_not_called()
    assert device.get_property("3") is False


async def test_wifi_goes_first_when_it_only_just_failed(off_wifi):
    device, api, reserve = off_wifi
    device._silent_since = None
    await device.async_set_property("3", True)
    assert api.status.call_count == 3
    reserve.set_multiple_values.assert_called_once()
    assert device.get_property("3") is True


async def test_failing_on_both_is_an_error(off_wifi):
    from homeassistant.exceptions import HomeAssistantError

    device, _, reserve = off_wifi
    reserve.set_multiple_values.side_effect = ConnectionError("not confirmed")
    with pytest.raises(HomeAssistantError):
        await device.async_set_property("3", True)
    assert device.get_property("3") is None
    reserve.close.assert_called_once()


async def test_the_state_is_read_over_bluetooth_while_wifi_is_gone(off_wifi):
    device, _, reserve = off_wifi
    await device._keep_up_over_reserve()
    await device._keep_up_over_reserve()
    reserve.status.assert_called_once()
    reserve.close.assert_called_once()
    assert device.get_property("3") is True

    device._reserve_at = device._reserve_tried = time() - 901
    reserve.in_range = False
    await device._keep_up_over_reserve()
    reserve.status.assert_called_once()
    assert device.get_property("3") is None


async def test_bluetooth_is_left_alone_while_wifi_works(off_wifi):
    device, _, reserve = off_wifi
    device._silent_since = None
    await device._keep_up_over_reserve()
    reserve.status.assert_not_called()


async def test_wifi_back_takes_over_from_what_bluetooth_said(off_wifi):
    device, api, _ = off_wifi
    device._reserve_state = {"3": True}
    api.status.return_value = {"dps": {"3": False}}
    device._refresh_cached_state()
    assert device.get_property("3") is False
    assert device._reserve_state == {} and not device._wifi_gone


async def _one_turn(device, mocker, turns=2):
    """Let the receive loop go round a few times."""
    left = [turns]

    async def sleep(_seconds):
        left[0] -= 1
        if left[0] <= 0:
            device._running = False

    mocker.patch("custom_components.tuya_selfhost.device.asyncio.sleep", new=sleep)
    device._running = True
    return [poll async for poll in device.async_receive()]


async def test_cutting_wifi_sends_every_command_over_bluetooth(off_wifi):
    device, api, reserve = off_wifi
    device._silent_since = None
    device._cached_state = {"updated_at": time(), "1": True}
    reserve.in_range = False
    device.set_link("ble")
    assert device.get_property("1") is True and not device.is_responding

    await device.async_set_property("3", True)
    reserve.set_multiple_values.assert_called_once_with({"3": True}, nowait=True)
    api.set_multiple_values.assert_not_called()
    api.status.assert_not_called()
    assert device.get_property("3") is True


async def test_with_wifi_cut_nothing_reaches_it(off_wifi, mocker):
    device, api, reserve = off_wifi
    device._cached_state = {"updated_at": time(), "1": True}
    device._silent_since = None
    loop = device.async_receive()
    device._running = True
    api.receive.return_value = {"dps": {"1": False}}
    api.status.return_value = {"dps": {"1": False}}
    await anext(loop)
    api.reset_mock()

    device.set_link("ble")
    left = [3]

    async def sleep(_seconds):
        left[0] -= 1
        device._running = left[0] > 0

    mocker.patch("custom_components.tuya_selfhost.device.asyncio.sleep", new=sleep)
    closed_first = []
    reserve.status.side_effect = lambda: closed_first.append(
        api.set_socketPersistent.called
    )
    assert [poll async for poll in loop] == []
    assert closed_first == [True]
    await device.async_refresh()
    api.status.assert_not_called()
    api.receive.assert_not_called()
    # The open connection is closed when Wi-Fi is cut, not on every turn; the other is the loop ending.
    assert api.set_socketPersistent.call_args_list == [mocker.call(False)] * 2
    reserve.status.assert_called_once()


async def test_a_wifi_answer_still_on_its_way_does_not_undo_a_command(off_wifi):
    device, _, _ = off_wifi

    async def answers():
        device.set_link("ble")
        await device.async_set_property("3", True)
        yield {"3": False, "full_poll": True}

    device.async_receive = answers
    await device.receive_loop()
    assert device.get_property("3") is True


async def test_wifi_back_on_is_polled_again(off_wifi, mocker):
    device, api, reserve = off_wifi
    device.set_link("ble")
    device.set_link("auto")
    assert not device._wifi_gone
    api.status.return_value = {"dps": {"3": False}}
    polls = await _one_turn(device, mocker, turns=1)
    assert polls[0] == {"3": False, "full_poll": True}
    reserve.status.assert_not_called()


async def test_wifi_only_never_uses_bluetooth(off_wifi):
    from homeassistant.exceptions import HomeAssistantError

    device, _, reserve = off_wifi
    device.set_link("wifi")
    assert not device.has_reserve
    with pytest.raises(HomeAssistantError):
        await device.async_set_property("3", True)
    device._silent_since = time() - 61
    await device._keep_up_over_reserve()
    await device.async_refresh_over_reserve()
    reserve.set_multiple_values.assert_not_called()
    reserve.status.assert_not_called()


async def test_what_bluetooth_said_is_forgotten_on_wifi_only_too(off_wifi):
    device, _, _ = off_wifi
    device._reserve_state = {"3": True}
    device.set_link("wifi")
    device._silent_since = time() - 61
    device._reserve_at = time() - 901
    await device._keep_up_over_reserve()
    assert device.get_property("3") is None


def test_a_sub_device_keeps_its_gateway(patched_hass, mock_api):
    device = TuyaLocalDevice(
        "Sensor", "gateway", "10.0.0.2", "key", 3.3, "child", patched_hass, link="ble"
    )
    assert device.link == "auto"
