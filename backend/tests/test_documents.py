import pytest


def test_create_document(make_document):
    doc = make_document()
    assert doc["number"] == "DOC-00001"
    assert doc["status"] == "draft"
    assert [e["action"] for e in doc["events"]] == ["create"]


def test_numbers_are_sequential_per_organization(client, make_document):
    assert make_document()["number"] == "DOC-00001"
    assert make_document(title="Рахунок №2", doc_type="invoice")["number"] == "DOC-00002"
    other = client.post("/api/v1/organizations", json={"name": "Інша організація"}).json()
    resp = client.post(
        "/api/v1/documents",
        json={"title": "Наказ №1", "doc_type": "order", "author": "Іван Бойко"},
        headers={"X-API-Key": other["api_key"]},
    )
    assert resp.json()["number"] == "DOC-00001"


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "ab", "doc_type": "contract", "author": "Олена"},
        {"title": "Нормальна назва", "doc_type": "unknown", "author": "Олена"},
        {"title": "Нормальна назва", "doc_type": "contract"},
    ],
)
def test_create_document_validation(client, org, payload):
    resp = client.post("/api/v1/documents", json=payload, headers=org["headers"])
    assert resp.status_code == 422


def test_list_filter_and_search(client, org, make_document):
    first = make_document(title="Договір оренди")
    make_document(title="Акт виконаних робіт", doc_type="act")
    client.post(f"/api/v1/documents/{first['id']}/submit", json={"actor": "Олена Коваль"}, headers=org["headers"])
    all_docs = client.get("/api/v1/documents", headers=org["headers"]).json()
    assert [d["title"] for d in all_docs] == ["Акт виконаних робіт", "Договір оренди"]
    in_review = client.get("/api/v1/documents?status=in_review", headers=org["headers"]).json()
    assert [d["id"] for d in in_review] == [first["id"]]
    found = client.get("/api/v1/documents?q=Акт", headers=org["headers"]).json()
    assert len(found) == 1 and found[0]["doc_type"] == "act"


def test_tenant_isolation(client, make_document):
    doc = make_document()
    other = client.post("/api/v1/organizations", json={"name": "Конкурент"}).json()
    headers = {"X-API-Key": other["api_key"]}
    assert client.get("/api/v1/documents", headers=headers).json() == []
    assert client.get(f"/api/v1/documents/{doc['id']}", headers=headers).status_code == 404
    resp = client.post(f"/api/v1/documents/{doc['id']}/submit", json={"actor": "Хтось"}, headers=headers)
    assert resp.status_code == 404


def test_approval_workflow(client, org, make_document):
    doc = make_document()
    url = f"/api/v1/documents/{doc['id']}"
    h = org["headers"]
    assert client.post(f"{url}/submit", json={"actor": "Олена Коваль"}, headers=h).json()["status"] == "in_review"
    rejected = client.post(f"{url}/reject", json={"actor": "Петро Мельник", "comment": "Немає реквізитів"}, headers=h)
    assert rejected.json()["status"] == "rejected"
    assert client.post(f"{url}/submit", json={"actor": "Олена Коваль"}, headers=h).json()["status"] == "in_review"
    approved = client.post(f"{url}/approve", json={"actor": "Петро Мельник"}, headers=h).json()
    assert approved["status"] == "approved"
    assert [e["action"] for e in approved["events"]] == ["create", "submit", "reject", "submit", "approve"]
    assert approved["events"][2]["comment"] == "Немає реквізитів"


def test_invalid_transitions(client, org, make_document):
    doc = make_document()
    url = f"/api/v1/documents/{doc['id']}"
    h = org["headers"]
    # Чернетку не можна погодити без подання на розгляд.
    assert client.post(f"{url}/approve", json={"actor": "Петро Мельник"}, headers=h).status_code == 409
    client.post(f"{url}/submit", json={"actor": "Олена Коваль"}, headers=h)
    # Відхилення без коментаря заборонене.
    assert client.post(f"{url}/reject", json={"actor": "Петро Мельник"}, headers=h).status_code == 422
    client.post(f"{url}/approve", json={"actor": "Петро Мельник"}, headers=h)
    # Погоджений документ незмінний.
    assert client.post(f"{url}/submit", json={"actor": "Олена Коваль"}, headers=h).status_code == 409


def test_document_not_found(client, org):
    assert client.get("/api/v1/documents/999", headers=org["headers"]).status_code == 404


def test_stats_cached_and_invalidated(client, org, make_document):
    h = org["headers"]
    doc = make_document()
    make_document(title="Лист-відповідь", doc_type="letter")
    first = client.get("/api/v1/stats", headers=h).json()
    assert first == {
        "total": 2,
        "by_status": {"draft": 2, "in_review": 0, "approved": 0, "rejected": 0},
        "cached": False,
    }
    assert client.get("/api/v1/stats", headers=h).json()["cached"] is True
    # Запис інвалідовує кеш статистики.
    client.post(f"/api/v1/documents/{doc['id']}/submit", json={"actor": "Олена Коваль"}, headers=h)
    fresh = client.get("/api/v1/stats", headers=h).json()
    assert fresh["cached"] is False
    assert fresh["by_status"]["in_review"] == 1
