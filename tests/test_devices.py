"""Unit tests for devices.py."""

from __future__ import annotations

from unittest.mock import MagicMock

from homeassistant.config_entries import ConfigEntry

from custom_components.ibc_boiler.const import CONF_HOST, DOMAIN, LoadType
from custom_components.ibc_boiler.coordinator import IBCRuntimeData
from custom_components.ibc_boiler.devices import (
    boiler_device_info,
    load_device_info,
    load_entity_unique_id,
)


def _make_runtime(site_name: str | None) -> IBCRuntimeData:
    return IBCRuntimeData(
        client=MagicMock(),
        coordinators={},
        info={"model": "CX 199", "fwversion": "2.01.7", "fwdate": "Dec 16 2024"},
        network={"mac": "AA-BB-CC-DD-EE-FF", "site_name": site_name},
        enabled_loads=[(1, LoadType.SET_POINT)],
        load_configs={},
    )


def test_default_site_name_falls_back_to_entry_title() -> None:
    entry = ConfigEntry(
        unique_id="aa:bb:cc:dd:ee:ff",
        title="IBC Boiler (192.168.1.50)",
        data={CONF_HOST: "192.168.1.50"},
    )
    runtime = _make_runtime("IBC-Boiler")

    boiler = boiler_device_info(entry, runtime)
    assert boiler["name"] == "IBC Boiler (192.168.1.50)"
    assert boiler["model"] == "CX 199"
    assert boiler["sw_version"] == "2.01.7 Dec 16 2024"

    load = load_device_info(entry, runtime, 1, LoadType.SET_POINT)
    assert load["name"] == "IBC Boiler (192.168.1.50) Load 1 (Set Point)"
    assert load["via_device"] == (DOMAIN, "aa:bb:cc:dd:ee:ff")
    assert load_entity_unique_id(entry, 1, "load_pump") == "aa:bb:cc:dd:ee:ff_load_1_load_pump"


def test_custom_site_name_is_used() -> None:
    entry = ConfigEntry(
        unique_id="aa:bb:cc:dd:ee:ff",
        title="Basement Boiler",
        data={CONF_HOST: "192.168.1.50"},
    )
    runtime = _make_runtime("Basement Boiler")

    assert boiler_device_info(entry, runtime)["name"] == "Basement Boiler"
    assert (
        load_device_info(entry, runtime, 5, LoadType.ON_DEMAND_DHW)["name"]
        == "Basement Boiler Load 5 (On-Demand DHW)"
    )
