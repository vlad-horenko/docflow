def test_create_organization_returns_api_key_once(client):
    resp = client.post("/api/v1/organizations", json={"name": "ФОП Шевченко"})
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["api_key"]) >= 40
    me = client.get("/api/v1/organizations/me", headers={"X-API-Key": data["api_key"]})
    assert me.status_code == 200
    assert me.json() == {"id": data["id"], "name": "ФОП Шевченко"}


def test_duplicate_organization_rejected(client, org):
    resp = client.post("/api/v1/organizations", json={"name": "ТОВ Тест"})
    assert resp.status_code == 409


def test_missing_api_key(client):
    assert client.get("/api/v1/documents").status_code == 401


def test_invalid_api_key(client):
    resp = client.get("/api/v1/documents", headers={"X-API-Key": "wrong"})
    assert resp.status_code == 401


def test_org_lookup_is_cached(client, org):
    from app.metrics import CACHE_REQUESTS

    before = CACHE_REQUESTS.labels("org", "hit")._value.get()
    client.get("/api/v1/organizations/me", headers=org["headers"])
    client.get("/api/v1/organizations/me", headers=org["headers"])
    after = CACHE_REQUESTS.labels("org", "hit")._value.get()
    assert after - before >= 1
