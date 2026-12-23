from __future__ import annotations

import os
from collections.abc import Generator

import httpx
import pytest


@pytest.fixture(scope="session")
def base_url() -> str:
    url = os.getenv("BASE_URL", "").strip()
    if not url:
        pytest.skip("Set BASE_URL environment variable to run live API tests.")
    return url.rstrip("/")


@pytest.fixture(scope="session")
def api_client(base_url: str) -> Generator[httpx.Client, None, None]:
    headers = {"Accept": "application/json"}
    token = os.getenv("API_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    with httpx.Client(base_url=base_url, headers=headers, timeout=10.0) as client:
        yield client
