"""Unit tests for __init__.py (setup, migration, load parsing, device removal)."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from custom_components.ibc_boiler import (
    _parse_enabled_loads,
    async_migrate_entry,
    async_remove_config_entry_device,
    async_setup_entry,
)
from custom_components.ibc_boiler.api import IBCConnectionError
from custom_components.ibc_boiler.const import (
    CONF_ERROR_LOG_SCAN_INTERVAL,
    CONF_LIFETIME_SCAN_INTERVAL,
    CONF_LIVE_SCAN_INTERVAL,
    CONF_LOAD_RUNTIME_SCAN_INTERVAL,
    CONF_SCAN_INTERVAL,
    CONF_SICC_SCAN_INTERVAL,
    DEFAULT_ERROR_LOG_SCAN_INTERVAL,
    DEFAULT_LIFETIME_SCAN_INTERVAL,
    DEFAULT_LOAD_RUNTIME_SCAN_INTERVAL,
    DOMAIN,
    LoadType,
)


def test_parse_enabled_loads() -> None:
    payload = {
        "Load1Type": 3,
        "Load2Type": 0,
        "Load3Type": "bad",
        "Load4Type": 6,
        "Load5Type": 7,
    }
    assert _parse_enabled_loads(payload) == [
        (1, LoadType.SET_POINT),
        (4, LoadType.ZONE_OF),
        (5, LoadType.ON_DEMAND_DHW),
    ]


def test_async_migrate_entry_v1_to_v3() -> None:
    hass = HomeAssistant()
    entry = ConfigEntry(version=1, options={CONF_SCAN_INTERVAL: 20})
    assert asyncio.run(async_migrate_entry(hass, entry)) is True
    assert entry.version == 3
    assert entry.options == {
        CONF_LIVE_SCAN_INTERVAL: 20,
        CONF_ERROR_LOG_SCAN_INTERVAL: DEFAULT_ERROR_LOG_SCAN_INTERVAL,
        CONF_LIFETIME_SCAN_INTERVAL: DEFAULT_LIFETIME_SCAN_INTERVAL,
        CONF_SICC_SCAN_INTERVAL: 20,
        CONF_LOAD_RUNTIME_SCAN_INTERVAL: DEFAULT_LOAD_RUNTIME_SCAN_INTERVAL,
    }


def test_async_migrate_entry_v2_to_v3_preserves_existing() -> None:
    hass = HomeAssistant()
    entry = ConfigEntry(
        version=2,
        options={
            CONF_LIVE_SCAN_INTERVAL: 15,
            CONF_ERROR_LOG_SCAN_INTERVAL: 90,
            CONF_LIFETIME_SCAN_INTERVAL: 600,
            CONF_SICC_SCAN_INTERVAL: 45,
        },
    )
    assert asyncio.run(async_migrate_entry(hass, entry)) is True
    assert entry.version == 3
    assert entry.options[CONF_LIVE_SCAN_INTERVAL] == 15
    assert entry.options[CONF_LOAD_RUNTIME_SCAN_INTERVAL] == DEFAULT_LOAD_RUNTIME_SCAN_INTERVAL


def test_async_setup_entry_schedules_initial_background_refreshes() -> None:
    async def _run() -> None:
        hass = HomeAssistant()
        entry = ConfigEntry(data={"host": "192.168.1.50"})

        fake_client = MagicMock()
        fake_client.host = "192.168.1.50"
        fake_client.async_get_info = AsyncMock(
            return_value={"model": "CX 199", "model_num": 23}
        )
        fake_client.async_get_network = AsyncMock(
            return_value={"mac": "AA:BB:CC:DD:EE:FF"}
        )
        fake_client.async_get_load_enum = AsyncMock(
            return_value={"Load1Type": 3, "Load5Type": 7}
        )
        fake_client.async_get_load_config = AsyncMock(
            return_value={"SupplySetPoint": 300}
        )
        fake_client.async_get_live = AsyncMock(return_value={"SupplyT": 192})
        # Even if lifetime fails on initial refresh, setup still succeeds.
        fake_client.async_get_lifetime = AsyncMock(
            side_effect=IBCConnectionError("slow")
        )
        fake_client.async_get_sicc = AsyncMock(return_value={"SIP_Online": 1})
        fake_client.async_get_load_runtime = AsyncMock(return_value={"SupplyT": 192})
        fake_client.async_query = AsyncMock(return_value={"Date": "00/00/1900"})

        with patch(
            "custom_components.ibc_boiler.IBCApiClient", return_value=fake_client
        ):
            assert await async_setup_entry(hass, entry) is True

        # Wait for the 4 background initial refresh tasks (error_log, lifetime, sicc, load_runtime).
        assert len(hass.tasks) == 4
        await asyncio.gather(*hass.tasks)

        assert entry.runtime_data.coordinators["sicc"].data == {"SIP_Online": 1}
        assert 1 in entry.runtime_data.load_runtime.data
        assert 5 in entry.runtime_data.load_runtime.data

        # Active boiler and active loads cannot be removed; stale load 2 can.
        parent = entry.unique_id
        assert (
            await async_remove_config_entry_device(
                hass, entry, DeviceEntry({(DOMAIN, parent)})
            )
            is False
        )
        assert (
            await async_remove_config_entry_device(
                hass, entry, DeviceEntry({(DOMAIN, f"{parent}_load_1")})
            )
            is False
        )
        assert (
            await async_remove_config_entry_device(
                hass, entry, DeviceEntry({(DOMAIN, f"{parent}_load_2")})
            )
            is True
        )

    asyncio.run(_run())
