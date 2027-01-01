"""
API Endpoint Tests
Comprehensive tests for all FastAPI routes.
"""

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
import asyncio
import pandas as pd
from unittest.mock import AsyncMock
from app.services.real_data_predictor import real_data_predictor
from app.config import settings

from app.main import app


# Sync test client
client = TestClient(app)


# ============== Health Check Tests ==============

class TestHealthEndpoints:
    """Test health check endpoints."""
    
    def test_root_endpoint(self):
        """Test root endpoint returns app info."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert data["name"] == settings.app_name
    
    def test_health_check(self):
        """Test health check endpoint."""
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["healthy", "degraded"]
        assert "version" in data
        assert "services" in data


# ============== Stock API Tests ==============

@pytest.mark.provider_integration
class TestStockEndpoints:
    """Test stock-related endpoints."""
    
    def test_get_stock_quote_valid(self):
        """Test getting a valid stock quote."""
        response = client.get("/api/v1/stocks/RELIANCE")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data
        assert data["data"]["symbol"] == "RELIANCE"
    
    def test_get_stock_quote_with_suffix(self):
        """Test stock symbol with .NS suffix."""
        response = client.get("/api/v1/stocks/TCS.NS")
        assert response.status_code == 200
    
    def test_get_stock_historical(self):
        """Test getting historical data."""
        response = client.get("/api/v1/stocks/INFY/historical?period=1M")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    
    def test_search_stocks(self):
        """Test stock search functionality."""
        response = client.get("/api/v1/stocks/search?query=TATA")
        assert response.status_code == 200
        data = response.json()
        assert "data" in data


# ============== Crypto API Tests ==============

@pytest.mark.provider_integration
class TestCryptoEndpoints:
    """Test cryptocurrency endpoints."""
    
    def test_get_crypto_list(self):
        """Test getting top cryptocurrencies."""
        response = client.get("/api/v1/crypto")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data
        assert isinstance(data["data"], list)
    
    def test_get_crypto_detail(self):
        """Test getting specific crypto details."""
        response = client.get("/api/v1/crypto/bitcoin")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


# ============== Commodities API Tests ==============

@pytest.mark.provider_integration
class TestCommoditiesEndpoints:
    """Test commodities endpoints."""
    
    def test_get_commodities_list(self):
        """Test getting commodities list."""
        response = client.get("/api/v1/commodities")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    
    def test_get_commodity_detail(self):
        """Test getting specific commodity."""
        response = client.get("/api/v1/commodities/gold")
        assert response.status_code == 200


# ============== Prediction API Tests ==============

class TestPredictionEndpoints:
    """Test prediction endpoints."""
    
    @pytest.fixture(autouse=True)
    def synthetic_history(self, monkeypatch):
        history = pd.DataFrame({"Close":[100+i*.25 for i in range(100)]}, index=pd.date_range("2026-06-01",periods=100,freq="B"))
        monkeypatch.setattr(real_data_predictor, "_fetch_historical_data", AsyncMock(return_value=history))

    def test_get_prediction(self):
        """Test getting stock prediction (next-day)."""
        response = client.get("/api/v1/predictions/RELIANCE")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data
        # API returns predicted_price for single prediction
        assert "predicted_price" in data["data"]
        assert data["data"]["horizon_bars"] == 1
        assert len(data["data"]["forecast"]) == 1
        assert data["data"]["confidence"] is None
    
    def test_get_weekly_prediction(self):
        """Test getting weekly stock prediction."""
        response = client.get("/api/v1/predictions/RELIANCE/weekly")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "data" in data
    
    def test_provider_outage(self, monkeypatch):
        monkeypatch.setattr(real_data_predictor,"_fetch_historical_data",AsyncMock(return_value=pd.DataFrame()))
        for path in ("/api/v1/predictions/UNAVAILABLE", "/api/v1/predictions/UNAVAILABLE/weekly", "/api/v1/predictions/UNAVAILABLE/accuracy"):
            response=client.get(path)
            assert response.status_code==503
            assert response.json()["detail"]["code"]=="HISTORY_UNAVAILABLE"
        batch=client.post("/api/v1/predictions/batch",json={"symbols":["UNAVAILABLE"]})
        assert batch.status_code==200
        assert batch.json()["data"]["predictions"][0]["code"]=="HISTORY_UNAVAILABLE"

    def test_accuracy_reports_walk_forward(self):
        response=client.get("/api/v1/predictions/TEST/accuracy")
        assert response.status_code==200
        assert len(response.json()["data"]["validation"]["metrics"])==7

    def test_prediction_invalid_symbol(self):
        """Test prediction with empty/invalid path."""
        # Empty symbol should return 404 or 422
        response = client.get("/api/v1/predictions/")
        assert response.status_code in [404, 307]  # 307 is redirect for trailing slash
    
    def test_get_models_status(self):
        """Test getting ML models status."""
        response = client.get("/api/v1/predictions/models/status")
        assert response.status_code == 200


# ============== Analysis API Tests ==============

@pytest.mark.provider_integration
class TestAnalysisEndpoints:
    """Test technical analysis endpoints."""
    
    def test_get_technical_indicators(self):
        """Test getting technical indicators."""
        response = client.get("/api/v1/analysis/RELIANCE/technical")
        assert response.status_code == 200
        data = response.json()
        # Response model returns data directly with indicators key
        assert "indicators" in data
        assert "symbol" in data
    
    def test_get_signals(self):
        """Test getting trading signals."""
        response = client.get("/api/v1/analysis/TCS/signals")
        assert response.status_code == 200
        data = response.json()
        # SignalResponse returns 'overall' not 'overall_signal'
        assert "overall" in data
        assert "signals" in data
    
    def test_get_support_resistance(self):
        """Test support/resistance levels."""
        response = client.get("/api/v1/analysis/HDFCBANK/support-resistance")
        assert response.status_code == 200
        data = response.json()
        assert "support_levels" in data
        assert "resistance_levels" in data
    
    def test_get_market_status(self):
        """Test market status endpoint."""
        response = client.get("/api/v1/analysis/market-status")
        assert response.status_code == 200
        data = response.json()
        # MarketStatusResponse returns is_trading not is_open
        assert "is_trading" in data
        assert "status" in data


# ============== Error Handling Tests ==============

class TestErrorHandling:
    """Test error handling."""
    
    def test_404_not_found(self):
        """Test 404 response for unknown endpoints."""
        response = client.get("/api/v1/unknown/endpoint")
        assert response.status_code == 404
        data = response.json()
        assert data["success"] is False
        assert "error" in data
    
    def test_validation_error(self):
        """Test validation error response."""
        response = client.post(
            "/api/v1/predictions/batch",
            json={}  # Missing required fields
        )
        # Application normalizes validation errors to HTTP 400.
        assert response.status_code == 400


# ============== Rate Limiting Tests ==============

class TestRateLimiting:
    """Test rate limiting functionality."""
    
    def test_rate_limit_headers(self):
        """Test that rate limit headers are present."""
        response = client.get("/api/v1/health")
        # Rate limit headers should be present
        assert "X-Request-ID" in response.headers
    
    def test_multiple_requests(self):
        """Test multiple rapid requests."""
        for _ in range(5):
            response = client.get("/api/v1/health")
            assert response.status_code == 200


# ============== CORS Tests ==============

class TestCORS:
    """Test CORS configuration."""
    
    def test_cors_headers(self):
        """Test CORS headers in response."""
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET"
            }
        )
        # Should allow CORS
        assert response.status_code in [200, 204]


# ============== WebSocket Tests ==============

class TestWebSocket:
    """Test WebSocket endpoints."""
    
    def test_websocket_stats(self):
        """Test WebSocket stats endpoint."""
        response = client.get("/ws/stats")
        assert response.status_code == 200
        data = response.json()
        assert "data" in data
        assert "active_connections" in data["data"]


# Pytest configuration
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
