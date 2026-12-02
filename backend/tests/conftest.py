import os

# Тестове оточення задається до імпорту застосунку (конфігурація — лише з env).
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["APP_ENV"] = "test"
os.environ["APP_VERSION"] = "0.0.0-test"

import fakeredis  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import cache  # noqa: E402
from app.db import Base, dispose_engine, get_engine  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client():
    dispose_engine()
    Base.metadata.create_all(get_engine())
    cache.set_redis(fakeredis.FakeRedis(decode_responses=True))
    with TestClient(create_app()) as test_client:
        yield test_client
    dispose_engine()


@pytest.fixture()
def org(client):
    resp = client.post("/api/v1/organizations", json={"name": "ТОВ Тест"})
    assert resp.status_code == 201
    data = resp.json()
    return {"id": data["id"], "headers": {"X-API-Key": data["api_key"]}}


@pytest.fixture()
def make_document(client, org):
    def _make(**overrides):
        payload = {
            "title": "Договір поставки №17",
            "doc_type": "contract",
            "body": "Текст договору",
            "author": "Олена Коваль",
        }
        payload.update(overrides)
        resp = client.post("/api/v1/documents", json=payload, headers=org["headers"])
        assert resp.status_code == 201, resp.text
        return resp.json()

    return _make
