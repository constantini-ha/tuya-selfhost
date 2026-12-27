"""A tinytuya-shaped transport that reaches the device over Bluetooth."""

from __future__ import annotations

import asyncio
import base64
import logging
import queue
from typing import Any

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from homeassistant.components import bluetooth as ha_bluetooth

from .discovery import uuid_from_advertisement
from .reserve import known_types, known_uuid, remember_uuid
from .manager import AbstaractTuyaBLEDeviceManager, TuyaBLEDeviceCredentials
from .tuya_ble import TuyaBLEDataPoint, TuyaBLEDataPointType, TuyaBLEDevice

_LOGGER = logging.getLogger(__name__)

CALL_TIMEOUT = 60
# A faint radio is only heard now and then; this long it may stay silent before a command gives up.
HEAR_TIMEOUT = 20
RECEIVE_TIMEOUT = 5
STATUS_SETTLE_STEPS = 20

# A Tuya module accepts one GATT session at a time, and the packet counter
# belongs to that session, so every transport for an address shares one.
_SHARED: dict[str, TuyaBLEDevice] = {}
_SHARED_LOCK = asyncio.Lock()


class StoredCredentials(AbstaractTuyaBLEDeviceManager):
    """Hands the protocol the credentials the config entry already holds."""

    def __init__(self, credentials: TuyaBLEDeviceCredentials) -> None:
        self._credentials = credentials

    async def get_device_credentials(
        self,
        address: str,
        force_update: bool = False,
        save_data: bool = False,
    ) -> TuyaBLEDeviceCredentials | None:
        """Return the stored credentials; nothing is fetched at runtime."""
        return self._credentials


class TuyaBleTransport:
    """The slice of tinytuya.Device that TuyaLocalDevice drives, over GATT.

    TuyaLocalDevice calls this from an executor thread, so every method here
    bridges back onto the event loop the Bluetooth stack lives on.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        device_id: str,
        local_key: str,
    ) -> None:
        self.id = device_id
        self.parent = None
        self.disabledetect = True
        self._hass = hass
        self._address = address.upper()
        self._device_id = device_id
        self._local_key = local_key
        self._device: TuyaBLEDevice | None = None
        self._updates: queue.Queue = queue.Queue()

    def _credentials(self, service_info) -> TuyaBLEDeviceCredentials:
        """Build credentials, taking the uuid from what the device broadcasts."""
        # The uuid rides in the scan response, which a faint radio rarely gets through.
        uuid = uuid_from_advertisement(service_info) or known_uuid(
            self._hass, self._address
        )
        if not uuid:
            raise ConnectionError(
                f"{self._address} has not broadcast its uuid clearly yet"
            )
        remember_uuid(self._hass, self._address, uuid)
        return TuyaBLEDeviceCredentials(
            uuid=uuid,
            local_key=self._local_key,
            device_id=self._device_id,
            category="",
            product_id="",
            device_name=None,
            product_model=None,
            product_name=None,
            functions=None,
            status_range=None,
        )

    # ------------------------------------------------------------------
    # bridging

    def _run(self, coro):
        future = asyncio.run_coroutine_threadsafe(coro, self._hass.loop)
        try:
            return future.result(CALL_TIMEOUT)
        except TimeoutError as err:
            # Left running, the command would go out on its own much later.
            future.cancel()
            raise ConnectionError(f"{self._address} took too long to answer") from err

    @property
    def in_range(self) -> bool:
        """Whether the radio is being heard right now."""
        if "bluetooth" not in self._hass.config.components:
            return False
        return bool(
            bluetooth.async_address_present(self._hass, self._address, connectable=True)
        )

    async def _async_device(self) -> TuyaBLEDevice:
        if self._device is not None:
            return self._device
        async with _SHARED_LOCK:
            existing = _SHARED.get(self._address)
            if existing is not None:
                self._device = existing
                existing.register_callback(self._on_datapoints)
                return existing
            return await self._async_connect()

    async def _async_connect(self) -> TuyaBLEDevice:
        ble_device = bluetooth.async_ble_device_from_address(
            self._hass, self._address, connectable=True
        )
        if ble_device is None:
            try:
                await bluetooth.async_process_advertisements(
                    self._hass,
                    lambda _info: True,
                    bluetooth.BluetoothCallbackMatcher(
                        address=self._address, connectable=True
                    ),
                    bluetooth.BluetoothScanningMode.ACTIVE,
                    HEAR_TIMEOUT,
                )
            except TimeoutError as err:
                raise ConnectionError(
                    f"{self._address} is out of Bluetooth range"
                ) from err
            ble_device = bluetooth.async_ble_device_from_address(
                self._hass, self._address, connectable=True
            )
        if ble_device is None:
            raise ConnectionError(f"{self._address} is out of Bluetooth range")
        service_info = ha_bluetooth.async_last_service_info(
            self._hass, self._address, connectable=True
        )
        if service_info is None:
            raise ConnectionError(f"{self._address} has not advertised yet")
        manager = StoredCredentials(self._credentials(service_info))
        device = TuyaBLEDevice(manager, ble_device)
        try:
            await device.initialize()
        except BaseException:
            await device.stop()
            raise
        device.register_callback(self._on_datapoints)
        _SHARED[self._address] = device
        self._device = device
        return device

    def _on_datapoints(self, datapoints: list[TuyaBLEDataPoint]) -> None:
        """Queue a push so receive() can hand it to the polling loop."""
        self._updates.put(self._as_dps(datapoints))

    def _as_dps(self, datapoints) -> dict[str, Any]:
        """The values as Wi-Fi gives them: a mode by name, raw bytes in base64."""
        types = known_types(self._hass, self._device_id) or {}
        dps = {}
        for dp in datapoints:
            value = dp.value
            if dp.type is TuyaBLEDataPointType.DT_ENUM:
                names = types.get(str(dp.id))
                if not isinstance(names, list) or not 0 <= value < len(names):
                    continue
                value = names[value]
            elif dp.type is TuyaBLEDataPointType.DT_RAW:
                value = base64.b64encode(value).decode()
            elif dp.type is TuyaBLEDataPointType.DT_BITMAP:
                value = int.from_bytes(value, "big")
            dps[str(dp.id)] = value
        return dps

    def _state(self, device: TuyaBLEDevice) -> dict[str, Any]:
        return self._as_dps(device.datapoints._datapoints.values())  # noqa: SLF001

    def _for_radio(self, dp_id: str, value: Any) -> tuple[TuyaBLEDataPointType, Any]:
        """The other way: Bluetooth takes a mode by its number and bytes as they are."""
        types = known_types(self._hass, self._device_id)
        kind = (types or {}).get(str(dp_id))
        if isinstance(value, bool):
            return TuyaBLEDataPointType.DT_BOOL, value
        if isinstance(value, int):
            if kind == "bitmap":
                return TuyaBLEDataPointType.DT_BITMAP, value.to_bytes(4, "big")
            return TuyaBLEDataPointType.DT_VALUE, value
        if isinstance(value, (bytes, bytearray)):
            return TuyaBLEDataPointType.DT_RAW, bytes(value)
        if types is None:
            # A mode sent as text is confirmed and ignored, so it would look done.
            raise ConnectionError(
                f"{self._address}: what datapoint {dp_id} takes over Bluetooth is not known yet"
            )
        if isinstance(kind, list):
            return TuyaBLEDataPointType.DT_ENUM, kind.index(value)
        if kind == "raw":
            return TuyaBLEDataPointType.DT_RAW, base64.b64decode(value)
        return TuyaBLEDataPointType.DT_STRING, str(value)

    # ------------------------------------------------------------------
    # the tinytuya surface

    def status(self) -> dict[str, Any]:
        device = self._run(self._async_device())
        self._run(self._async_status(device))
        return {"dps": self._state(device)}

    async def _async_status(self, device: TuyaBLEDevice) -> None:
        """Ask for the state and give the datapoint notifications time to land."""
        await device.update()
        heard = 0
        for _ in range(STATUS_SETTLE_STEPS):
            await asyncio.sleep(0.25)
            if heard and len(device.datapoints) == heard:
                return
            heard = len(device.datapoints)

    def updatedps(self, dps=None) -> dict[str, Any]:
        return self.status()

    def receive(self) -> dict[str, Any] | None:
        """Block briefly for a pushed update, like the TCP receive loop does."""
        try:
            return {"dps": self._updates.get(timeout=RECEIVE_TIMEOUT)}
        except queue.Empty:
            return None

    def heartbeat(self, nowait: bool = True):
        self._run(self._async_device())
        return None

    def set_dps(self, value, dp_index, nowait: bool = False):
        return self.set_multiple_values({dp_index: value}, nowait=nowait)

    def set_multiple_values(self, properties: dict, nowait: bool = False):
        values = {int(k): self._for_radio(k, v) for k, v in properties.items()}
        device = self._run(self._async_device())

        async def _write():
            device.datapoints.begin_update()
            for dp_id, (kind, value) in values.items():
                datapoint = device.get_or_create_datapoint(dp_id, kind, value)
                await datapoint.set_value(value)
            await device.datapoints.end_update()

        self._run(_write())
        return {
            "dps": {**self._state(device), **{str(k): v for k, v in properties.items()}}
        }

    # Settings that only mean something to a TCP socket.
    def set_socketPersistent(self, *_args, **_kwargs) -> None:
        return None

    def set_socketRetryLimit(self, *_args, **_kwargs) -> None:
        return None

    def set_version(self, *_args, **_kwargs) -> None:
        return None

    def set_dpsUsed(self, *_args, **_kwargs) -> None:
        return None

    def close(self) -> None:
        device = _SHARED.pop(self._address, None)
        if device is not None:
            self._run(device.stop())
        self._device = None
