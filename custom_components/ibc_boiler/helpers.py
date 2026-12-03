"""Shared value-coercion and unit-conversion helpers for IBC V-10 payloads."""

from __future__ import annotations

from typing import Any

from .const import NOT_CONNECTED_SENTINEL


def as_float(value: Any) -> float | None:
    """Coerce a JSON value to float, rejecting None, booleans, and non-numbers."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def as_int(value: Any) -> int | None:
    """Coerce a JSON value to int, rejecting None, booleans, and non-numbers."""
    f = as_float(value)
    return None if f is None else int(f)


def str_or_none(value: Any) -> str | None:
    """Return a stripped non-empty string, or None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def temp_c(value: Any) -> float | None:
    """Convert a V-10 quarter-°C field to °C, dropping the -32766 sentinel.

    All temperatures in the V-10 JSON are stored as quarter-degrees Celsius
    (°C * 4). Home Assistant receives °C and handles user display units.
    """
    f = as_float(value)
    if f is None or f == NOT_CONNECTED_SENTINEL:
        return None
    return f / 4


def pressure_tenths_psi(value: Any) -> float | None:
    """Convert an integer-tenths-of-psi field (e.g. or=7 InletPressure) to psi."""
    f = as_float(value)
    return None if f is None else f / 10
