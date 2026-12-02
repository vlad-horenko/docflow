import redis

from app import cache


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "version": "0.0.0-test"}


def test_readyz_ok(client):
    resp = client.get("/readyz")
    assert resp.status_code == 200
    assert resp.json()["checks"] == {"postgres": "ok", "redis": "ok"}


class _BrokenRedis:
    def __getattr__(self, name):
        def _fail(*args, **kwargs):
            raise redis.ConnectionError("redis down")

        return _fail


def test_readyz_degraded_without_redis(client):
    cache.set_redis(_BrokenRedis())
    resp = client.get("/readyz")
    # Кеш — необов'язкова залежність: сервіс лишається готовим.
    assert resp.status_code == 200
    assert resp.json()["checks"]["redis"] == "fail"


def test_api_works_without_redis(client, org, make_document):
    make_document()
    cache.set_redis(_BrokenRedis())
    resp = client.get("/api/v1/stats", headers=org["headers"])
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["cached"] is False


def test_metrics_exposed(client, org, make_document):
    make_document()
    client.get("/api/v1/documents", headers=org["headers"])
    body = client.get("/metrics").text
    assert 'http_requests_total{method="GET",path="/api/v1/documents",status="200"}' in body
    assert "http_request_duration_seconds_bucket" in body
    assert 'docflow_documents_created_total{doc_type="contract"}' in body
    assert 'docflow_app_info{env="test",version="0.0.0-test"} 1.0' in body
