"""Pytest configuration and lightweight Home Assistant stubs.

Allows running unit tests on platforms where Home Assistant itself is not
installed (e.g. Windows). If `homeassistant` is already importable, the real
package is used untouched.
"""

from __future__ import annotations

import asyncio
import sys
import types
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any, Generic, TypeVar

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _install_ha_stubs() -> None:
    if "homeassistant" in sys.modules:
        return
    try:
        import homeassistant  # noqa: F401

        return
    except ImportError:
        pass

    def _pkg(name: str) -> types.ModuleType:
        mod = types.ModuleType(name)
        mod.__path__ = []  # type: ignore[attr-defined]
        sys.modules[name] = mod
        return mod

    def _mod(name: str) -> types.ModuleType:
        mod = types.ModuleType(name)
        sys.modules[name] = mod
        return mod

    _pkg("homeassistant")
    _pkg("homeassistant.components")
    _pkg("homeassistant.helpers")

    # homeassistant.const
    const = _mod("homeassistant.const")

    class Platform(StrEnum):
        SENSOR = "sensor"
        BINARY_SENSOR = "binary_sensor"

    class EntityCategory(StrEnum):
        CONFIG = "config"
        DIAGNOSTIC = "diagnostic"

    class UnitOfTemperature(StrEnum):
        CELSIUS = "°C"
        FAHRENHEIT = "°F"

    class UnitOfPressure(StrEnum):
        PSI = "psi"

    class UnitOfTime(StrEnum):
        HOURS = "h"
        SECONDS = "s"

    class UnitOfElectricCurrent(StrEnum):
        MICROAMPERE = "µA"

    class UnitOfPower(StrEnum):
        WATT = "W"

    const.Platform = Platform
    const.EntityCategory = EntityCategory
    const.UnitOfTemperature = UnitOfTemperature
    const.UnitOfPressure = UnitOfPressure
    const.UnitOfTime = UnitOfTime
    const.UnitOfElectricCurrent = UnitOfElectricCurrent
    const.UnitOfPower = UnitOfPower

    # homeassistant.core
    core = _mod("homeassistant.core")

    class HomeAssistant:
        def __init__(self) -> None:
            self.bus = _FakeBus()
            self.config_entries = _FakeConfigEntries()
            self.tasks: list[asyncio.Task[Any]] = []

        def async_create_background_task(
            self, coro: Any, name: str | None = None, **_kwargs: Any
        ) -> asyncio.Task[Any]:
            task = asyncio.create_task(coro, name=name)
            self.tasks.append(task)
            return task

    class _FakeBus:
        def __init__(self) -> None:
            self.events: list[tuple[str, dict[str, Any]]] = []

        def async_fire(self, event_type: str, event_data: dict[str, Any]) -> None:
            self.events.append((event_type, event_data))

    class _FakeConfigEntries:
        def __init__(self) -> None:
            self.updated: list[tuple[Any, dict[str, Any]]] = []
            self.forwarded: list[tuple[Any, list[Any]]] = []
            self.reloaded: list[str] = []

        def async_update_entry(self, entry: Any, **kwargs: Any) -> None:
            if "options" in kwargs:
                entry.options = kwargs["options"]
            if "version" in kwargs:
                entry.version = kwargs["version"]
            if "data" in kwargs:
                entry.data = kwargs["data"]
            self.updated.append((entry, kwargs))

        async def async_forward_entry_setups(
            self, entry: Any, platforms: list[Any]
        ) -> None:
            self.forwarded.append((entry, list(platforms)))

        async def async_unload_platforms(
            self, entry: Any, platforms: list[Any]
        ) -> bool:
            return True

        async def async_reload(self, entry_id: str) -> None:
            self.reloaded.append(entry_id)

    def callback(func: Any) -> Any:
        return func

    core.HomeAssistant = HomeAssistant
    core.callback = callback

    # homeassistant.config_entries
    ce = _mod("homeassistant.config_entries")
    _T = TypeVar("_T")

    class ConfigEntry(Generic[_T]):
        def __init__(
            self,
            *,
            entry_id: str = "entry_1",
            unique_id: str | None = "aa:bb:cc:dd:ee:ff",
            title: str = "IBC Boiler (192.168.1.50)",
            data: dict[str, Any] | None = None,
            options: dict[str, Any] | None = None,
            version: int = 3,
        ) -> None:
            self.entry_id = entry_id
            self.unique_id = unique_id
            self.title = title
            self.data = data or {}
            self.options = options or {}
            self.version = version
            self.runtime_data: Any = None
            self._on_unload: list[Any] = []
            self._update_listeners: list[Any] = []

        def async_on_unload(self, func: Any) -> Any:
            self._on_unload.append(func)
            return func

        def add_update_listener(self, listener: Any) -> Any:
            self._update_listeners.append(listener)
            return listener

    class ConfigFlow:
        def __init_subclass__(cls, **kwargs: Any) -> None:
            super().__init_subclass__()

    class OptionsFlow:
        config_entry: Any = None

    ce.ConfigEntry = ConfigEntry
    ce.ConfigFlow = ConfigFlow
    ce.ConfigFlowResult = dict
    ce.OptionsFlow = OptionsFlow

    # homeassistant.helpers.aiohttp_client
    aiohttp_helper = _mod("homeassistant.helpers.aiohttp_client")
    aiohttp_helper.async_get_clientsession = lambda hass: None

    # homeassistant.helpers.device_registry
    dev_reg = _mod("homeassistant.helpers.device_registry")
    dev_reg.CONNECTION_NETWORK_MAC = "mac"

    class DeviceInfo(dict):
        pass

    class DeviceEntry:
        def __init__(self, identifiers: set[tuple[str, str]]) -> None:
            self.identifiers = identifiers

    def format_mac(mac: str) -> str:
        raw = mac.replace(":", "").replace("-", "").replace(".", "").lower()
        if len(raw) == 12:
            return ":".join(raw[i : i + 2] for i in range(0, 12, 2))
        return mac.lower()

    dev_reg.DeviceInfo = DeviceInfo
    dev_reg.DeviceEntry = DeviceEntry
    dev_reg.format_mac = format_mac

    # homeassistant.helpers.entity_platform
    ep = _mod("homeassistant.helpers.entity_platform")
    ep.AddEntitiesCallback = Any

    # homeassistant.helpers.typing
    ha_typing = _mod("homeassistant.helpers.typing")
    ha_typing.StateType = Any

    # homeassistant.helpers.selector
    sel = _mod("homeassistant.helpers.selector")

    class NumberSelectorMode(StrEnum):
        BOX = "box"
        SLIDER = "slider"

    @dataclass
    class NumberSelectorConfig:
        min: int = 0
        max: int = 100
        step: int = 1
        unit_of_measurement: str | None = None
        mode: NumberSelectorMode = NumberSelectorMode.BOX

    class NumberSelector:
        def __init__(self, config: NumberSelectorConfig) -> None:
            self.config = config

    sel.NumberSelector = NumberSelector
    sel.NumberSelectorConfig = NumberSelectorConfig
    sel.NumberSelectorMode = NumberSelectorMode

    # homeassistant.helpers.update_coordinator
    uc = _mod("homeassistant.helpers.update_coordinator")

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator(Generic[_T]):
        def __init__(
            self,
            hass: Any,
            logger: Any,
            *,
            name: str,
            config_entry: Any = None,
            update_interval: timedelta | None = None,
        ) -> None:
            self.hass = hass
            self.logger = logger
            self.name = name
            self.config_entry = config_entry
            self.update_interval = update_interval
            self.data: Any = None
            self.last_update_success: bool = True

        async def _async_update_data(self) -> Any:
            raise NotImplementedError

        async def async_refresh(self) -> None:
            try:
                self.data = await self._async_update_data()
                self.last_update_success = True
            except UpdateFailed:
                self.last_update_success = False

        async def async_config_entry_first_refresh(self) -> None:
            self.data = await self._async_update_data()
            self.last_update_success = True

    class CoordinatorEntity(Generic[_T]):
        def __init__(self, coordinator: Any) -> None:
            self.coordinator = coordinator

        @property
        def available(self) -> bool:
            return bool(self.coordinator.last_update_success)

    uc.DataUpdateCoordinator = DataUpdateCoordinator
    uc.CoordinatorEntity = CoordinatorEntity
    uc.UpdateFailed = UpdateFailed

    # homeassistant.components.sensor
    sensor_mod = _mod("homeassistant.components.sensor")

    class SensorDeviceClass(StrEnum):
        TEMPERATURE = "temperature"
        PRESSURE = "pressure"
        CURRENT = "current"
        POWER = "power"
        DURATION = "duration"

    class SensorStateClass(StrEnum):
        MEASUREMENT = "measurement"
        TOTAL_INCREASING = "total_increasing"

    @dataclass(frozen=True, kw_only=True)
    class SensorEntityDescription:
        key: str
        translation_key: str | None = None
        device_class: SensorDeviceClass | None = None
        state_class: SensorStateClass | None = None
        native_unit_of_measurement: str | None = None
        entity_category: EntityCategory | None = None

    class SensorEntity:
        pass

    sensor_mod.SensorDeviceClass = SensorDeviceClass
    sensor_mod.SensorStateClass = SensorStateClass
    sensor_mod.SensorEntityDescription = SensorEntityDescription
    sensor_mod.SensorEntity = SensorEntity

    # homeassistant.components.binary_sensor
    bs_mod = _mod("homeassistant.components.binary_sensor")

    class BinarySensorDeviceClass(StrEnum):
        RUNNING = "running"
        HEAT = "heat"
        CONNECTIVITY = "connectivity"

    @dataclass(frozen=True, kw_only=True)
    class BinarySensorEntityDescription:
        key: str
        translation_key: str | None = None
        device_class: BinarySensorDeviceClass | None = None
        entity_category: EntityCategory | None = None

    class BinarySensorEntity:
        pass

    bs_mod.BinarySensorDeviceClass = BinarySensorDeviceClass
    bs_mod.BinarySensorEntityDescription = BinarySensorEntityDescription
    bs_mod.BinarySensorEntity = BinarySensorEntity


def _install_third_party_stubs() -> None:
    if "aiohttp" not in sys.modules:
        try:
            import aiohttp  # noqa: F401
        except ImportError:
            aiohttp_mod = types.ModuleType("aiohttp")

            class ClientError(Exception):
                pass

            class ClientTimeout:
                def __init__(self, total: float | None = None) -> None:
                    self.total = total

            aiohttp_mod.ClientError = ClientError  # type: ignore[attr-defined]
            aiohttp_mod.ClientTimeout = ClientTimeout  # type: ignore[attr-defined]
            sys.modules["aiohttp"] = aiohttp_mod

    if "voluptuous" not in sys.modules:
        try:
            import voluptuous  # noqa: F401
        except ImportError:
            vol_mod = types.ModuleType("voluptuous")

            class Required:
                def __init__(self, key: Any, default: Any = None) -> None:
                    self.schema = key
                    self.default = default

                def __hash__(self) -> int:
                    return hash(self.schema)

                def __eq__(self, other: object) -> bool:
                    return isinstance(other, Required) and self.schema == other.schema

            class Schema:
                def __init__(self, schema: Any) -> None:
                    self.schema = schema

            vol_mod.Required = Required  # type: ignore[attr-defined]
            vol_mod.Schema = Schema  # type: ignore[attr-defined]
            sys.modules["voluptuous"] = vol_mod


_install_third_party_stubs()
_install_ha_stubs()
