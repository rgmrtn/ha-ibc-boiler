"""Unit tests for config_flow.py."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

from custom_components.ibc_boiler.api import IBCAuthError
from custom_components.ibc_boiler.config_flow import _resolve_unique_id


def test_resolve_unique_id_uses_mac_and_ignores_default_site_name() -> None:
    client = MagicMock()
    client.async_get_network = AsyncMock(
        return_value={"mac": "AA-BB-CC-DD-EE-FF", "site_name": "IBC-Boiler"}
    )
    uid, title = asyncio.run(_resolve_unique_id(client, "192.168.1.50"))
    assert uid == "aa:bb:cc:dd:ee:ff"
    assert title == "IBC Boiler (192.168.1.50)"


def test_resolve_unique_id_uses_custom_site_name() -> None:
    client = MagicMock()
    client.async_get_network = AsyncMock(
        return_value={"mac": "AA:BB:CC:DD:EE:FF", "site_name": "Mechanical Room"}
    )
    uid, title = asyncio.run(_resolve_unique_id(client, "192.168.1.50"))
    assert uid == "aa:bb:cc:dd:ee:ff"
    assert title == "Mechanical Room"


def test_resolve_unique_id_falls_back_on_api_error() -> None:
    client = MagicMock()
    client.async_get_network = AsyncMock(side_effect=IBCAuthError("403"))
    uid, title = asyncio.run(_resolve_unique_id(client, "Boiler.Local"))
    assert uid == "boiler.local"
    assert title == "IBC Boiler (Boiler.Local)"
