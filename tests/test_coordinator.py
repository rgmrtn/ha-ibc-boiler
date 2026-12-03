"""Unit tests for coordinators (coordinator.py)."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.ibc_boiler.api import (
    IBCAuthError,
    IBCConnectionError,
    IBCResponseError,
)
from custom_components.ibc_boiler.const import EVENT_ERROR_LOGGED
from custom_components.ibc_boiler.coordinator import (
    IBCErrorLogCoordinator,
    IBCLifetimeCoordinator,
    IBCLiveCoordinator,
    IBCLoadRuntimeCoordinator,
    IBCSiccCoordinator,
)


def _make_client() -> MagicMock:
    client = MagicMock()
    client.host = "192.168.1.50"
    client.async_get_live = AsyncMock(return_value={"SupplyT": 192})
    client.async_get_lifetime = AsyncMock(return_value={"PowerOnHrs": 100})
    client.async_get_sicc = AsyncMock(return_value={"SIP_Online": 1})
    client.async_get_load_runtime = AsyncMock(return_value={"SupplyT": 180})
    client.async_query = AsyncMock(return_value={"Date": "00/00/1900"})
    return client


def test_coordinators_pass_config_entry() -> None:
    hass = HomeAssistant()
    entry = ConfigEntry(data={"host": "192.168.1.50"})
    client = _make_client()

    live = IBCLiveCoordinator(hass, entry, client)
    lifetime = IBCLifetimeCoordinator(hass, entry, client, live_coordinator=live)
    sicc = IBCSiccCoordinator(hass, entry, client, live_coordinator=live)
    errlog = IBCErrorLogCoordinator(hass, entry, client, live_coordinator=live)
    load_rt = IBCLoadRuntimeCoordinator(
        hass, entry, client, [(1, 3)], live_coordinator=live
    )

    for coord in (live, lifetime, sicc, errlog, load_rt):
        assert coord.config_entry is entry


def test_live_coordinator_raises_update_failed_on_all_api_errors() -> None:
    hass = HomeAssistant()
    entry = ConfigEntry(data={"host": "192.168.1.50"})
    client = _make_client()
    live = IBCLiveCoordinator(hass, entry, client)

    for exc in (
        IBCConnectionError("timeout"),
        IBCResponseError("bad json"),
        IBCAuthError("401"),
    ):
        client.async_get_live.side_effect = exc
        with pytest.raises(UpdateFailed):
            asyncio.run(live._async_update_data())


def test_fail_quiet_when_live_ok_vs_unavailable_when_live_down() -> None:
    hass = HomeAssistant()
    entry = ConfigEntry(data={"host": "192.168.1.50"})
    client = _make_client()
    live = IBCLiveCoordinator(hass, entry, client)
    sicc = IBCSiccCoordinator(hass, entry, client, live_coordinator=live)

    # First poll succeeds
    asyncio.run(sicc.async_refresh())
    assert sicc.data == {"SIP_Online": 1}
    assert sicc.last_update_success is True

    # Transient SICC error while live is healthy -> keeps last payload, stays available
    client.async_get_sicc.side_effect = IBCConnectionError("blip")
    live.last_update_success = True
    asyncio.run(sicc.async_refresh())
    assert sicc.data == {"SIP_Online": 1}
    assert sicc.last_update_success is True

    # Same error when live coordinator is down -> marks SICC unavailable too
    live.last_update_success = False
    asyncio.run(sicc.async_refresh())
    assert sicc.last_update_success is False


def test_load_runtime_partial_failure_vs_full_outage() -> None:
    hass = HomeAssistant()
    entry = ConfigEntry(data={"host": "192.168.1.50"})
    client = _make_client()
    live = IBCLiveCoordinator(hass, entry, client)
    load_rt = IBCLoadRuntimeCoordinator(
        hass, entry, client, [(1, 3), (5, 7)], live_coordinator=live
    )

    async def _ok(load_no: int) -> dict[str, Any]:
        return {"Load": load_no - 1, "SupplyT": 200}

    client.async_get_load_runtime = AsyncMock(side_effect=_ok)
    asyncio.run(load_rt.async_refresh())
    assert load_rt.data == {1: {"Load": 0, "SupplyT": 200}, 5: {"Load": 4, "SupplyT": 200}}

    # Partial failure (load 5 fails, load 1 succeeds) keeps previous payload for load 5
    async def _partial(load_no: int) -> dict[str, Any]:
        if load_no == 5:
            raise IBCAuthError("403")
        return {"Load": 0, "SupplyT": 220}

    client.async_get_load_runtime = AsyncMock(side_effect=_partial)
    live.last_update_success = True
    asyncio.run(load_rt.async_refresh())
    assert load_rt.last_update_success is True
    assert load_rt.data[1]["SupplyT"] == 220
    assert load_rt.data[5]["SupplyT"] == 200

    # All loads fail while live is down -> marks unavailable
    client.async_get_load_runtime = AsyncMock(side_effect=IBCConnectionError("down"))
    live.last_update_success = False
    asyncio.run(load_rt.async_refresh())
    assert load_rt.last_update_success is False


def test_error_log_baseline_event_and_clear() -> None:
    hass = HomeAssistant()
    entry = ConfigEntry(data={"host": "192.168.1.50"})
    client = _make_client()
    coord = IBCErrorLogCoordinator(hass, entry, client)
    coord.set_model_info(model="CX 199", model_num=23)

    first = {
        "log_no": 1,
        "Date": "05/20/2026",
        "Time": "10:00:00",
        "MajErr": 0x40,
        "MinErr": 0,
        "SysErr": 0,
        "CombiErr": 1,
        "InletTemp": 120,
        "InletPressure": 165,
    }
    client.async_query = AsyncMock(return_value=first)
    asyncio.run(coord.async_refresh())
    # Baseline must not fire an event.
    assert coord.last_error_message == "No CBI"
    assert hass.bus.events == []

    # Polling the same entry again must not fire an event.
    asyncio.run(coord.async_refresh())
    assert hass.bus.events == []

    # A new entry fires EVENT_ERROR_LOGGED.
    second = dict(first, Time="10:05:00", MajErr=0, MinErr=0x0001)
    client.async_query = AsyncMock(return_value=second)
    asyncio.run(coord.async_refresh())
    assert coord.last_error_message == "Flame Sig/Vent Blocked"
    assert len(hass.bus.events) == 1
    ev_type, payload = hass.bus.events[0]
    assert ev_type == EVENT_ERROR_LOGGED
    assert payload["message"] == "Flame Sig/Vent Blocked"
    assert payload["inlet_temp_c"] == 30.0
    assert payload["inlet_pressure_psi"] == 16.5

    # Clearing the boiler error log clears stale last_error state.
    client.async_query = AsyncMock(return_value={"Date": "00/00/1900"})
    asyncio.run(coord.async_refresh())
    assert coord.last_error_entry is None
    assert coord.last_error_message is None
