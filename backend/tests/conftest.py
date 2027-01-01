"""
Pytest configuration and fixtures.
"""

import pytest
import asyncio
from typing import Generator
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="module")
def client() -> Generator[TestClient, None, None]:
    """Create test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sample_stock_symbols():
    """Sample stock symbols for testing."""
    return ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK"]


@pytest.fixture
def sample_prediction_request():
    """Sample prediction request payload."""
    return {
        "symbol": "RELIANCE",
        "horizon": "7d"
    }


@pytest.fixture
def mock_stock_data():
    """Mock stock data for testing."""
    return {
        "symbol": "RELIANCE",
        "name": "Reliance Industries Ltd",
        "price": 2456.30,
        "change": 25.40,
        "change_percent": 1.05,
        "open": 2430.00,
        "high": 2480.00,
        "low": 2420.00,
        "volume": 5000000,
        "market_cap": 1660000000000
    }


@pytest.fixture(autouse=True)
def no_external_socket_in_offline_tests(request, monkeypatch):
    """Prevent accidental non-loopback network connects in the offline test suite."""
    if request.node.get_closest_marker("provider_integration"):
        return
    import socket
    original = socket.socket.connect
    def checked_connect(sock, address):
        if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1", "localhost"):
            raise AssertionError("External provider connection forbidden in offline tests")
        return original(sock, address)
    monkeypatch.setattr(socket.socket, "connect", checked_connect)
