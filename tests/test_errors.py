"""Unit tests for the V-10 error log decoder (errors.py)."""

from __future__ import annotations

import json
from pathlib import Path

from custom_components.ibc_boiler.errors import decode_error_entry, is_empty_slot

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "docs" / "samples"


def test_is_empty_slot() -> None:
    assert is_empty_slot(None) is True
    assert is_empty_slot({}) is True
    assert is_empty_slot({"Date": "00/00/1900"}) is True
    assert is_empty_slot({"Date": "12/30/1999"}) is False


def test_no_errors_returns_none_string() -> None:
    assert decode_error_entry({}) == "None"
    assert decode_error_entry({"MinErr": 0, "MajErr": 0, "SysErr": 0}) == "None"


def test_sample_or07_combi_no_cbi() -> None:
    sample = json.loads((SAMPLES_DIR / "or07_idx01.json").read_text())
    assert decode_error_entry(sample, model="CX 199", model_num=23) == "No CBI"


def test_combi_cbi_subcodes() -> None:
    assert decode_error_entry({"MajErr": 0x40, "CombiErr": 0x01}, model_num=23) == "No CBI"
    assert (
        decode_error_entry({"MajErr": 0x40, "CombiErr": 0x02}, model_num=24)
        == "Diverter Not Detect"
    )
    assert (
        decode_error_entry({"MajErr": 0x40, "CombiErr": 0x04}, model_num=23)
        == "No Inlet Temp. Sensor"
    )
    assert (
        decode_error_entry({"MajErr": 0x40, "CombiErr": 0x08}, model_num=23)
        == "No Outlet Temp. Sensor"
    )
    # Fallback to "No CBI" when CombiErr has no recognized bit set.
    assert decode_error_entry({"MajErr": 0x40, "CombiErr": 0x00}, model_num=23) == "No CBI"
    # Non-combi ignores out-of-range BIT6 rather than raising IndexError.
    assert decode_error_entry({"MajErr": 0x40, "CombiErr": 0x01}, model_num=10) == "None"


def test_large_boiler_bit4_high_low_gas_pressure() -> None:
    # Regression test: large boilers override MajErr BIT4 (0x10), not BIT2 (0x04).
    assert (
        decode_error_entry({"MajErr": 0x10}, model="SL 70-700")
        == "High/Low Gas Pressure"
    )
    assert (
        decode_error_entry({"MajErr": 0x10}, model="SL 85-850")
        == "High/Low Gas Pressure"
    )
    # Non-large boiler keeps standard "Roll Out Switch" for BIT4 (0x10).
    assert decode_error_entry({"MajErr": 0x10}, model="SL 20-115") == "Roll Out Switch"


def test_bit_escalation_and_downgrade() -> None:
    # MinErr BIT4 (0x10) -> Water High Limit (hard)
    assert decode_error_entry({"MinErr": 0x10}) == "Water High Limit"
    # MinErr BIT5 (0x20) -> Vent High Limit (hard)
    assert decode_error_entry({"MinErr": 0x20}) == "Vent High Limit"
    # MajErr BIT2 (0x04) -> downgraded to soft error
    assert decode_error_entry({"MajErr": 0x04}, model="SL 20-115") == "Sec/Indoor Sensor"
    assert decode_error_entry({"MajErr": 0x04}, model="CX 199") == "Temp. Probe Error"


def test_sim_overrides_and_signed_sim_status() -> None:
    # SIM model overrides SOFT1 BIT0 and SOFT2 BIT9 / BIT11 and MajErr BIT5 (0x20)
    assert (
        decode_error_entry({"MinErr": 0x0001}, model="SL 20-115 G3")
        == "Flame Sig/Vent Blocked"
    )
    assert decode_error_entry({"MinErr": 0x0001}, model="SL 20-115") == "Low RPM/Air Flow"
    assert decode_error_entry({"MajErr": 0x20}, model="CX 199") == "Vent High Pressure"

    # Signed int32 negative SIM_Status: -285212672 == 0xEF000000
    # Sets bits 29, 30, 31 (Burner On Call, Gas Valve Open, Flame Detected);
    # bits 24..27 (0x0F000000) are not in _SIM_MASKS and must not appear.
    assert decode_error_entry({"SIM_Status": -285212672}, model="CX 199") == (
        "SIM Burner On Call; SIM Gas Valve Open; SIM Flame Detected"
    )
    # Non-SIM model ignores SIM_Status.
    assert decode_error_entry({"SIM_Status": -285212672}, model="SL 20-115") == "None"


def test_system_errors() -> None:
    assert decode_error_entry({"SysErr": 0x01 | 0x80}) == "CANbus; FRAM Module"
