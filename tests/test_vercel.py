"""Runs last: the reset deletes what the other tests share."""

import pytest
from fastapi.testclient import TestClient

from chainscope.cli.seed import DEMO_EMAIL, DEMO_PASSWORD
from chainscope.config import Settings, get_settings
from tests.conftest import sign_in


def test_demo_reset(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    url = "/api/v1/demo/reset"
    headers = {"Authorization": "Bearer cron-secret"}
    settings = get_settings()
    monkeypatch.setattr(settings, "cron_secret", "cron-secret")
    assert client.get(url, headers=headers).status_code == 404

    monkeypatch.setattr(settings, "demo", True)
    assert client.get(url).status_code == 401

    visitor = {"email": "visitor@example.com", "password": "ChangeMe1234!", "display_name": "Visitor"}
    assert client.post("/api/v1/auth/register", json=visitor).status_code == 200
    assert client.get(url, headers=headers).status_code == 200
    sign_in(client, DEMO_EMAIL, DEMO_PASSWORD)
    assert client.post("/api/v1/auth/login", json=visitor).status_code == 401


def test_database_url_of_a_hosting_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CHAINSCOPE_DATABASE_URL")
    monkeypatch.setenv(
        "DATABASE_URL_UNPOOLED",
        "postgres://u:p%40ss@db.example/app?sslmode=require&channel_binding=require",
    )
    assert Settings().database_url == "postgresql+asyncpg://u:p%40ss@db.example/app?ssl=require"
