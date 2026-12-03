"""Unit tests for binary_sensor.py Servicing bitfield and SICC connectivity."""

from __future__ import annotations

from custom_components.ibc_boiler.binary_sensor import (
    BOILER_BINARY_DESCRIPTIONS,
    LOAD_BINARY_DESCRIPTIONS,
)

_BOILER = {d.key: d for d in BOILER_BINARY_DESCRIPTIONS}
_LOAD = {d.key: d for d in LOAD_BINARY_DESCRIPTIONS}


def test_servicing_zero_all_off() -> None:
    data = {"Servicing": 0}
    assert _BOILER["remote_mode"].is_on_fn(data) is False
    assert _BOILER["summer_off"].is_on_fn(data) is False
    for load_no in range(1, 6):
        assert _LOAD["load_servicing"].is_on_fn(data, load_no) is False
        assert _LOAD["load_pump"].is_on_fn(data, load_no) is False
        assert _LOAD["load_calling"].is_on_fn(data, load_no) is False


def test_servicing_per_load_calling_does_not_trigger_summer_off() -> None:
    # Load 1 calling (bit 16) + pump (bit 8); Load 5 calling (bit 20)
    data = {"Servicing": (1 << 16) | (1 << 8) | (1 << 20)}
    assert _BOILER["remote_mode"].is_on_fn(data) is False
    assert _BOILER["summer_off"].is_on_fn(data) is False

    assert _LOAD["load_calling"].is_on_fn(data, 1) is True
    assert _LOAD["load_pump"].is_on_fn(data, 1) is True
    assert _LOAD["load_servicing"].is_on_fn(data, 1) is False

    assert _LOAD["load_calling"].is_on_fn(data, 5) is True
    assert _LOAD["load_pump"].is_on_fn(data, 5) is False

    assert _LOAD["load_calling"].is_on_fn(data, 2) is False


def test_remote_mode_suppresses_per_load_bits() -> None:
    # 0xFFFF is the Remote mode sentinel; it must NOT turn on all load pumps/servicing.
    data = {"Servicing": 0xFFFF}
    assert _BOILER["remote_mode"].is_on_fn(data) is True
    assert _BOILER["summer_off"].is_on_fn(data) is False
    for load_no in range(1, 6):
        assert _LOAD["load_servicing"].is_on_fn(data, load_no) is False
        assert _LOAD["load_pump"].is_on_fn(data, load_no) is False
        assert _LOAD["load_calling"].is_on_fn(data, load_no) is False


def test_summer_off_suppresses_per_load_bits() -> None:
    for val in (0x00FF0000, 0x01000000):
        data = {"Servicing": val}
        assert _BOILER["remote_mode"].is_on_fn(data) is False
        assert _BOILER["summer_off"].is_on_fn(data) is True
        for load_no in range(1, 6):
            assert _LOAD["load_servicing"].is_on_fn(data, load_no) is False
            assert _LOAD["load_pump"].is_on_fn(data, load_no) is False
            assert _LOAD["load_calling"].is_on_fn(data, load_no) is False


def test_missing_or_invalid_servicing_returns_none() -> None:
    for data in ({}, {"Servicing": None}, {"Servicing": "bad"}):
        assert _BOILER["remote_mode"].is_on_fn(data) is None
        assert _BOILER["summer_off"].is_on_fn(data) is None
        assert _LOAD["load_pump"].is_on_fn(data, 1) is None


def test_sicc_online() -> None:
    assert _BOILER["sicc_online"].is_on_fn({"SIP_Online": 1}) is True
    assert _BOILER["sicc_online"].is_on_fn({"SIP_Online": 0}) is False
    assert _BOILER["sicc_online"].is_on_fn({}) is None
