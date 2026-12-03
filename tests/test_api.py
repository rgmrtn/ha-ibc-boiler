"""Unit tests for api.py."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.ibc_boiler.api import (
    IBCApiClient,
    IBCAuthError,
    IBCConnectionError,
    IBCResponseError,
    normalize_host,
)


class _FakeResponse:
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self._body = body

    async def text(self) -> str:
        return self._body

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None


def _client_with_response(status: int, body: str) -> IBCApiClient:
    client = IBCApiClient(HomeAssistant(), "192.168.1.50")
    session = MagicMock()
    session.get = MagicMock(return_value=_FakeResponse(status, body))
    client._session = session
    return client


def test_normalize_host() -> None:
    assert normalize_host("192.168.1.50") == "192.168.1.50"
    assert normalize_host("  http://192.168.1.50/index.php  ") == "192.168.1.50"
    assert normalize_host("HTTPS://Boiler.Local:8080/") == "boiler.local:8080"
    assert normalize_host("   ") == ""


def test_async_query_success() -> None:
    payload = {"rbid": 0, "dump": 19, "object_no": 19, "SupplyT": 192}
    client = _client_with_response(200, json.dumps(payload))
    assert asyncio.run(client.async_query(19)) == payload


def test_async_query_error_cases() -> None:
    # 401/403 -> IBCAuthError
    with pytest.raises(IBCAuthError):
        asyncio.run(_client_with_response(401, "").async_query(19))
    with pytest.raises(IBCAuthError):
        asyncio.run(_client_with_response(403, "").async_query(19))

    # 500 -> IBCResponseError
    with pytest.raises(IBCResponseError):
        asyncio.run(_client_with_response(500, "err").async_query(19))

    # Non-JSON -> IBCResponseError
    with pytest.raises(IBCResponseError):
        asyncio.run(_client_with_response(200, "<html>nope</html>").async_query(19))

    # Empty JSON -> IBCResponseError
    with pytest.raises(IBCResponseError):
        asyncio.run(_client_with_response(200, "{}").async_query(19))

    # fail_code != 0 -> IBCResponseError
    with pytest.raises(IBCResponseError):
        asyncio.run(
            _client_with_response(200, json.dumps({"fail_code": -1})).async_query(19)
        )

    # dump mismatch -> IBCResponseError
    with pytest.raises(IBCResponseError):
        asyncio.run(
            _client_with_response(200, json.dumps({"dump": 11})).async_query(19)
        )


def test_async_query_connection_error() -> None:
    client = IBCApiClient(HomeAssistant(), "192.168.1.50")
    session = MagicMock()
    session.get = MagicMock(side_effect=OSError("network unreachable"))
    client._session = session
    with pytest.raises(IBCConnectionError):
        asyncio.run(client.async_query(19))
