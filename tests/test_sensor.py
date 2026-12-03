"""Unit tests for sensor.py and helpers.py."""

from __future__ import annotations

from unittest.mock import MagicMock

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo

from custom_components.ibc_boiler.const import NOT_CONNECTED_SENTINEL, LoadType
from custom_components.ibc_boiler.helpers import (
    as_float,
    as_int,
    pressure_tenths_psi,
    str_or_none,
    temp_c,
)
from custom_components.ibc_boiler.sensor import (
    LOAD_CONFIG_DESCRIPTIONS_BY_TYPE,
    SENSOR_DESCRIPTIONS,
    IBCLastErrorSensor,
    _fault_text,
    _flame_current,
    _load_on_time_description,
)

_SENSORS = {d.key: d for d in SENSOR_DESCRIPTIONS}


def test_helpers_reject_bool_and_handle_sentinels() -> None:
    assert as_float(True) is None
    assert as_float(False) is None
    assert as_int(True) is None
    assert as_int("42") == 42
    assert as_float("16.6") == 16.6
    assert as_float("bad") is None
    assert str_or_none("  ") is None
    assert str_or_none(" Standby ") == "Standby"
    assert temp_c(192) == 48.0
    assert temp_c(NOT_CONNECTED_SENTINEL) is None
    assert temp_c(None) is None
    assert pressure_tenths_psi(170) == 17.0
    assert pressure_tenths_psi("") is None
    assert pressure_tenths_psi(None) is None


def test_fault_text_and_flame_current() -> None:
    assert _fault_text("None") is None
    assert _fault_text("none") is None
    assert _fault_text("") is None
    assert _fault_text("Low Water Pressure") == "Low Water Pressure"
    assert _flame_current(2490) == 10.0
    assert _flame_current(None) is None


def test_duration_sensors_have_duration_device_class() -> None:
    assert _SENSORS["power_on_hours"].device_class == SensorDeviceClass.DURATION
    assert _SENSORS["burner_on_hours"].device_class == SensorDeviceClass.DURATION
    assert _load_on_time_description(1).device_class == SensorDeviceClass.DURATION


def test_static_load_config_sensors_have_no_state_class() -> None:
    for load_type in (LoadType.SET_POINT, LoadType.ON_DEMAND_DHW):
        for desc in LOAD_CONFIG_DESCRIPTIONS_BY_TYPE[load_type]:
            assert desc.state_class is None


def test_last_error_sensor_non_numeric_inlet_pressure_does_not_raise() -> None:
    # Regression test: non-numeric InletPressure used to raise TypeError on None / 10.
    coord = MagicMock()
    coord.last_error_message = "No CBI"
    coord.last_error_entry = {
        "log_no": 1,
        "Date": "12/30/1999",
        "Time": "19:07:16",
        "MajErr": 64,
        "MinErr": 0,
        "SysErr": 0,
        "CombiErr": 1,
        "SIM_Status": 0,
        "FanRPM": 411,
        "FlameSense": 0,
        "InletTemp": 124,
        "OutletTemp": 130,
        "BoardTemp": 109,
        "InletPressure": "",
    }
    entry = ConfigEntry(unique_id="aa:bb:cc:dd:ee:ff")
    sensor = IBCLastErrorSensor(coord, entry, DeviceInfo())

    assert sensor.native_value == "No CBI"
    attrs = sensor.extra_state_attributes
    assert attrs is not None
    assert attrs["inlet_pressure_psi"] is None
    assert attrs["inlet_temp_c"] == 31.0

    # Valid integer tenths of psi still converts cleanly.
    coord.last_error_entry["InletPressure"] = 170
    assert sensor.extra_state_attributes["inlet_pressure_psi"] == 17.0


def test_last_error_sensor_truncates_over_255_chars() -> None:
    coord = MagicMock()
    coord.last_error_message = "X" * 300
    coord.last_error_entry = None
    sensor = IBCLastErrorSensor(coord, ConfigEntry(), DeviceInfo())
    val = sensor.native_value
    assert isinstance(val, str)
    assert len(val) == 255
    assert val.endswith("...")
