"""Adding an account device the LAN scan could not find."""

from unittest.mock import MagicMock, patch

from custom_components.tuya_selfhost.cloud_api import where_unreachable
from custom_components.tuya_selfhost.helpers import scanner

HOUSE = "200.1.1.1"


def _found(light_ip):
    return {
        "plug": {"ip": HOUSE, "exists": True},
        "switch": {"ip": HOUSE, "exists": True},
        "light": {"ip": light_ip, "exists": False},
    }


def test_same_internet_means_an_isolated_wifi():
    assert where_unreachable(_found(HOUSE), "light") == "not_on_lan"


def test_another_public_address_means_another_internet():
    assert where_unreachable(_found("189.2.2.2"), "light") == "other_internet"


def test_without_addresses_it_cannot_tell():
    assert where_unreachable(_found(""), "light") == "not_on_lan"
    assert where_unreachable({"light": {"ip": "189.2.2.2"}}, "light") == "not_on_lan"


def test_setup_asks_silent_devices_to_answer():
    with patch.object(scanner, "scan_devices", return_value={}) as scan:
        assert scanner.find_device("light")["ip"] is None
    assert scan.call_args.kwargs["ask"] is True


def _scan(ask):
    selector = MagicMock()
    selector.select.return_value = []
    with (
        patch.object(scanner, "_ask") as asked,
        patch.object(scanner.socket, "socket") as sock,
        patch.object(scanner.selectors, "DefaultSelector", return_value=selector),
    ):
        scanner.scan_devices({"nobody"}, timeout=0.2, ask=ask)
    ports = [c.args[0][1] for c in sock.return_value.bind.call_args_list]
    return asked, ports


def test_a_scan_that_asks_sends_the_request_and_hears_the_answer_port():
    asked, ports = _scan(ask=True)
    asked.assert_called()
    assert scanner.ASK_PORT in ports


def test_the_sweep_only_listens():
    asked, ports = _scan(ask=False)
    asked.assert_not_called()
    assert scanner.ASK_PORT not in ports
