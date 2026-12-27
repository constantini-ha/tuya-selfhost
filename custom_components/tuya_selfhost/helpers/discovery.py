"""
Active Tuya LAN discovery.

When a router hands out new DHCP leases (e.g. after a reboot) a Tuya device
can change IP. The integration then keeps trying the stale ``host`` stored in
the config entry, the device goes unavailable, and the user has to reconfigure
it by hand.

Tuya devices do not all announce themselves unprompted -- in particular
protocol 3.4/3.5 devices stay silent until they receive a discovery request
broadcast to UDP port 7000, at which point they reply with their id (``gwId``),
current IP and ``productKey``. ``tinytuya``'s scanner sends exactly that request,
so ``tinytuya.find_device``/``tinytuya.deviceScan`` locate devices regardless of
how their IP changed. This is the same mechanism the config flow already uses via
``scan_for_device`` and the one ``localtuya`` uses to find devices in seconds.

This module runs two active-scan tasks:

- a fast sweep (every ``SWEEP_INTERVAL``) that relocates *unreachable* configured
  devices: it looks up the current IP by device id and updates the config entry's
  host in place. The existing update-listener reload then reconnects the device on
  the new IP -- no manual reconfiguration, no cloud round-trip, history preserved.
  Reachable devices are never scanned, so there is no traffic while healthy.
  A device the broadcast never finds is then looked for by connecting to port
  6668 across its old /24 and asking each new answer for its id and key.
- a slower full scan (every ``SCAN_INTERVAL``) that, from a single
  ``deviceScan``: (a) warns, once per device per HA start, when a *configured*
  device reports a ``productKey`` its config file does not list under
  ``products`` (so the config can be improved); and (b) raises an
  ``integration_discovery`` flow for each *unconfigured* device found, so it
  surfaces in Home Assistant for one-click setup (with the built-in ignore).

References:
- tinytuya scanner discovery request (port 7000 for v3.5 devices):
  https://github.com/jasonacox/tinytuya/blob/master/tinytuya/scanner.py
- the integration's own config-flow scan: config_flow.scan_for_device
"""

import asyncio
import ipaddress
import logging
import time
from datetime import timedelta

from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval

from ..const import (
    CONF_DEVICE_CID,
    CONF_DEVICE_ID,
    CONF_LINK,
    CONF_LOCAL_KEY,
    CONF_PROTOCOL_VERSION,
    CONF_TYPE,
    DATA_DISCOVERY,
    DOMAIN,
    LINK_BLE,
)
from . import scanner
from .config import get_device_id
from .device_config import get_config

_LOGGER = logging.getLogger(__name__)

# How often to look for unreachable devices. Reachable devices are skipped, so
# a healthy system generates no scan traffic; an unreachable device is normally
# relocated on the first sweep after it drops. The listen is passive and lasts
# up to 18 s, so 20 s keeps it listening almost without gaps while one is missing.
SWEEP_INTERVAL = timedelta(seconds=20)

# How often to run the full network scan (product-id check + new-device
# discovery). Infrequent, since neither action is time critical.
SCAN_INTERVAL = timedelta(minutes=10)

# Some devices never answer the broadcast (a 3.5 bulb on a mesh node, 01/12/2026), so a device
# the sweep cannot hear is looked for on port 6668 across its old /24, at most this often.
PROBE_INTERVAL = timedelta(minutes=5)
PROBE_TIMEOUT = 1.5
PROBE_PARALLEL = 64


def _find_devices(device_ids):
    """Locate devices by id on the LAN (blocking; run in executor).

    One passive listen resolves every wanted id at once (``helpers.scanner``
    avoids tinytuya's ``select()``-based loop, which breaks with fds > 1024).
    Returns ``{gwId: info}``; empty on any error.
    """
    try:
        return scanner.scan_devices(set(device_ids))
    except Exception:
        _LOGGER.exception("Falha na varredura LAN")
        return {}


async def _open_port(ip: str) -> bool:
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, scanner.TUYA_PORT), PROBE_TIMEOUT
        )
    except (OSError, TimeoutError):
        return False
    writer.close()
    return True


def _host(entry):
    return {**entry.data, **entry.options}.get(CONF_HOST)


def _scan_all():
    """Scan the LAN for all Tuya devices (blocking; run in executor)."""
    try:
        return scanner.scan_all()
    except Exception:
        _LOGGER.exception("Falha no scan completo da LAN")
        return {}


class TuyaLANRediscovery:
    """Active LAN discovery for Tuya devices."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._unsub_sweep = None
        self._unsub_scan = None
        self._scanning = False
        self._probed = None
        # device ids already warned about an unmatched product id this run.
        self._warned_products = set()
        # gwIds an integration_discovery flow has already been raised for.
        self._discovered = set()

    @callback
    def async_start(self) -> None:
        """Begin periodic discovery tasks."""
        if self._unsub_sweep is None:
            self._unsub_sweep = async_track_time_interval(
                self._hass, self._async_sweep, SWEEP_INTERVAL
            )
        if self._unsub_scan is None:
            self._unsub_scan = async_track_time_interval(
                self._hass, self._async_discovery_scan, SCAN_INTERVAL
            )

    @callback
    def async_stop(self, event=None) -> None:
        """Stop periodic discovery tasks."""
        for attr in ("_unsub_sweep", "_unsub_scan"):
            unsub = getattr(self, attr)
            if unsub is not None:
                unsub()
                setattr(self, attr, None)

    def _unreachable_entries(self):
        """Yield (entry, device_id) for configured devices not returning state."""
        domain_data = self._hass.data.get(DOMAIN, {})
        for entry in self._hass.config_entries.async_entries(DOMAIN):
            device_id = entry.data.get(CONF_DEVICE_ID)
            if not device_id or entry.options.get(CONF_LINK) == LINK_BLE:
                continue
            bucket = domain_data.get(get_device_id(entry.data))
            device = bucket.get("device") if bucket else None
            # No device object yet (setup not complete / failed) or it has gone
            # quiet -> treat as unreachable and worth a scan. Asking whether it
            # ever answered skips every device that moved while it was working,
            # which is exactly when a DHCP reshuffle strands one.
            if device is not None and device.is_responding:
                continue
            yield entry, device_id

    async def _async_sweep(self, now=None) -> None:
        """Scan for any unreachable devices and update changed hosts."""
        if self._scanning:
            return
        targets = list(self._unreachable_entries())
        if not targets:
            return

        self._scanning = True
        try:
            located = await self._hass.async_add_executor_job(
                _find_devices, [device_id for _, device_id in targets]
            )
            missing = []
            for entry, device_id in targets:
                found = located.get(device_id)
                ip = found.get("ip") if found else None
                if ip:
                    self._relocate(entry, ip)
                else:
                    missing.append(entry)
            waited = time.monotonic() - (self._probed or 0)
            if missing and (self._probed is None or waited >= PROBE_INTERVAL.total_seconds()):
                self._probed = time.monotonic()
                gone = {entry.entry_id for entry, _ in targets}
                for entry, ip in await self._async_probe(missing, gone):
                    self._relocate(entry, ip)
        finally:
            self._scanning = False

    async def _async_probe(self, missing, gone):
        """Pair silent devices with hosts answering on port 6668 that no working device holds."""
        wanted = [
            entry
            for entry in missing
            if entry.data.get(CONF_LOCAL_KEY) and not entry.data.get(CONF_DEVICE_CID)
        ]
        networks = set()
        for entry in wanted:
            try:
                networks.add(ipaddress.ip_network(f"{_host(entry)}/24", strict=False))
            except ValueError:
                continue
        if not networks:
            return []
        busy = {
            _host(entry)
            for entry in self._hass.config_entries.async_entries(DOMAIN)
            if entry.entry_id not in gone
        }
        hosts = sorted(
            {str(ip) for net in networks for ip in net.hosts()} - busy,
            key=ipaddress.ip_address,
        )
        gate = asyncio.Semaphore(PROBE_PARALLEL)

        async def probe(ip):
            async with gate:
                return ip if await _open_port(ip) else None

        candidates = [ip for ip in await asyncio.gather(*map(probe, hosts)) if ip]
        found = []
        for entry in wanted:
            config = {**entry.data, **entry.options}
            for ip in candidates:
                if await self._hass.async_add_executor_job(
                    scanner.answers_as,
                    ip,
                    entry.data[CONF_DEVICE_ID],
                    config[CONF_LOCAL_KEY],
                    config.get(CONF_PROTOCOL_VERSION),
                ):
                    found.append((entry, ip))
                    candidates.remove(ip)
                    break
        return found

    @callback
    def _relocate(self, entry, ip) -> None:
        current = _host(entry)
        if ip == current:
            return
        # WARNING, not INFO: an IP change is a notable operational event
        # the user may want to see, and config entries commonly run at
        # log level WARNING (which would suppress INFO).
        _LOGGER.warning(
            "%s: LAN IP changed to %s (was %s); updating configuration",
            entry.title,
            ip,
            current,
        )
        # Write the new host wherever it currently takes effect: always
        # to data, and also to options when options carries the host
        # (the options flow stores it there, overriding data), so the
        # merged config actually changes and the entry reloads.
        new_options = entry.options
        if CONF_HOST in entry.options:
            new_options = {**entry.options, CONF_HOST: ip}
        self._hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, CONF_HOST: ip},
            options=new_options,
        )

    async def _async_discovery_scan(self, now=None) -> None:
        """Full LAN scan: product-id check for known devices, discover new ones."""
        if self._scanning:
            return
        self._scanning = True
        try:
            found = await self._hass.async_add_executor_job(_scan_all)
            if not found:
                return

            by_gwid = {}
            for info in found.values():
                gwid = info.get("gwId")
                if gwid:
                    by_gwid[gwid] = info

            configured = {}
            for entry in self._hass.config_entries.async_entries(DOMAIN):
                device_id = entry.data.get(CONF_DEVICE_ID)
                if device_id:
                    configured[device_id] = entry

            for gwid, info in by_gwid.items():
                entry = configured.get(gwid)
                if entry is not None:
                    # Skip sub-devices for now, the WiFi reported product id is for the hub
                    if not entry.data.get(CONF_DEVICE_CID):
                        await self._check_product(entry, info.get("productKey"))
                else:
                    self._discover_new(gwid, info)
        finally:
            self._scanning = False

    async def _check_product(self, entry, product_id) -> None:
        """Warn once per run when a configured device's product id is unlisted."""
        device_id = entry.data.get(CONF_DEVICE_ID)
        config_type = entry.data.get(CONF_TYPE)
        if not product_id or not config_type or device_id in self._warned_products:
            return
        config = await self._hass.async_add_executor_job(get_config, config_type)
        if config is None or config.matches_product(product_id):
            return
        # WARNING so it is visible under HA's default log level; once per device
        # per run to avoid noise.
        self._warned_products.add(device_id)
        _LOGGER.warning(
            "%s: device product id %s is not listed in its config (%s); "
            "if your device is an exact match for the config please report it so support can be improved",
            entry.title,
            product_id,
            config_type,
        )

    @callback
    def _discover_new(self, gwid, info) -> None:
        """Raise an integration_discovery flow for a not-yet-configured device."""
        if gwid in self._discovered:
            return
        self._discovered.add(gwid)
        self._hass.async_create_task(
            self._hass.config_entries.flow.async_init(
                DOMAIN,
                context={"source": SOURCE_INTEGRATION_DISCOVERY},
                data={
                    CONF_DEVICE_ID: gwid,
                    CONF_HOST: info.get("ip"),
                    "product_id": info.get("productKey"),
                    "version": info.get("version"),
                },
            )
        )


async def async_start_discovery(hass: HomeAssistant) -> None:
    """Start the shared LAN discovery service if not already running."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get(DATA_DISCOVERY) is not None:
        return

    rediscovery = TuyaLANRediscovery(hass)
    domain_data[DATA_DISCOVERY] = rediscovery
    rediscovery.async_start()


@callback
def async_stop_discovery(hass: HomeAssistant) -> None:
    """Stop the shared LAN discovery service if running."""
    domain_data = hass.data.get(DOMAIN, {})
    rediscovery = domain_data.pop(DATA_DISCOVERY, None)
    if rediscovery is not None:
        rediscovery.async_stop()
