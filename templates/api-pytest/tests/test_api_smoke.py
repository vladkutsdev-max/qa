from __future__ import annotations

import httpx
import pytest


@pytest.mark.smoke
def test_health_endpoint(api_client: httpx.Client) -> None:
    response = api_client.get("/health")
    assert response.status_code == 200
    assert response.elapsed.total_seconds() < 2.0


@pytest.mark.security
def test_protected_endpoint_rejects_unauthenticated(base_url: str) -> None:
    with httpx.Client(base_url=base_url, timeout=10.0) as anon_client:
        response = anon_client.get("/api/me")
        assert response.status_code == 401
