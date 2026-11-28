"""
tests/conftest.py — Pytest fixtures shared across all test modules.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client() -> TestClient:
    """A synchronous TestClient that wraps the FastAPI app."""

    with TestClient(app) as c:
        yield c

