import os
import pytest
from fastapi.testclient import TestClient
from fastapi import Request

# Configure test environment variables before importing app
TEST_ADMIN_KEY = "test_super_secret_admin_key_12345"
os.environ["ADMIN_API_KEY"] = TEST_ADMIN_KEY

from backend.main import (
    app,
    get_client_ip,
    check_research_rate_limit,
    _client_requests,
    MAX_RESEARCH_PER_WINDOW
)


@pytest.fixture(autouse=True)
def reset_rate_limit_state():
    """Ensure clean rate limiting state between tests."""
    _client_requests.clear()
    yield
    _client_requests.clear()


@pytest.fixture
def client():
    """FastAPI TestClient fixture."""
    return TestClient(app)


def test_unauthenticated_memory_access_blocked(client):
    """Confirm /api/memory returns HTTP 401 when X-API-Key is omitted."""
    resp = client.get("/api/memory")
    assert resp.status_code == 401
    assert "detail" in resp.json()
    assert "Invalid or missing X-API-Key" in resp.json()["detail"]


def test_invalid_api_key_memory_access_blocked(client):
    """Confirm /api/memory returns HTTP 401 when an incorrect X-API-Key is sent."""
    resp = client.get("/api/memory", headers={"X-API-Key": "wrong_key_xyz"})
    assert resp.status_code == 401
    assert "detail" in resp.json()
    assert "Invalid or missing X-API-Key" in resp.json()["detail"]


def test_valid_api_key_memory_access_allowed(client):
    """Confirm /api/memory returns HTTP 200 with dashboard data when valid key is provided."""
    resp = client.get("/api/memory", headers={"X-API-Key": TEST_ADMIN_KEY})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert "summary" in data
    assert "findings" in data
    assert "sessions" in data


def test_research_endpoint_input_validation(client):
    """Confirm /api/research rejects empty, short, or placeholder queries."""
    # 1. Empty query
    resp1 = client.post("/api/research", json={"query": ""})
    assert resp1.status_code in (400, 422)

    # 2. Query shorter than 10 chars
    resp2 = client.post("/api/research", json={"query": "short"})
    assert resp2.status_code in (400, 422)

    # 3. Default Swagger 'string' placeholder
    resp3 = client.post("/api/research", json={"query": "string"})
    assert resp3.status_code in (400, 422)


def test_research_endpoint_rate_limiting():
    """Confirm in-memory rate limiter blocks requests exceeding the window limit with HTTP 429."""
    from fastapi import HTTPException

    # Simulate allowed burst up to MAX_RESEARCH_PER_WINDOW
    for _ in range(MAX_RESEARCH_PER_WINDOW):
        dummy_req = Request({
            "type": "http",
            "headers": [(b"x-forwarded-for", b"198.51.100.42")],
            "client": ("198.51.100.42", 12345)
        })
        check_research_rate_limit(dummy_req)

    # The next request from the same IP must trigger 429 Too Many Requests
    with pytest.raises(HTTPException) as exc_info:
        dummy_req = Request({
            "type": "http",
            "headers": [(b"x-forwarded-for", b"198.51.100.42")],
            "client": ("198.51.100.42", 12345)
        })
        check_research_rate_limit(dummy_req)

    assert exc_info.value.status_code == 429
    assert "Rate limit exceeded" in exc_info.value.detail


def test_public_health_endpoint_open(client):
    """Confirm the root endpoint / remains publicly accessible for cloud health checks."""
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("status") == "healthy"


def test_client_ip_anti_spoofing():
    """Verify get_client_ip safely parses proxy chains and rejects spoofed headers."""
    # 1. Chain with spoofed initial IP: rightmost (appended by proxy) should be selected
    req_spoofed = Request({
        "type": "http",
        "headers": [(b"x-forwarded-for", b"1.1.1.1, 203.0.113.195")],
        "client": ("10.0.0.1", 12345)
    })
    assert get_client_ip(req_spoofed) == "203.0.113.195"

    # 2. Malformed IP in header falls back safely to peer host
    req_malformed = Request({
        "type": "http",
        "headers": [(b"x-forwarded-for", b"malformed_injection;drop table")],
        "client": ("198.51.100.77", 12345)
    })
    assert get_client_ip(req_malformed) == "198.51.100.77"
