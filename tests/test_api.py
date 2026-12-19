import pytest
from app.main import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json["status"] == "ok"


def test_crud_flow(client):
    r = client.post("/tasks", json={"title": "Write Dockerfile"})
    assert r.status_code == 201
    tid = r.json["id"]
    assert client.get(f"/tasks/{tid}").json["title"] == "Write Dockerfile"
    assert client.put(f"/tasks/{tid}", json={"done": True}).json["done"] is True
    assert any(t["id"] == tid for t in client.get("/tasks").json)
    assert client.delete(f"/tasks/{tid}").status_code == 204
    assert client.get(f"/tasks/{tid}").status_code == 404


def test_validation(client):
    assert client.post("/tasks", json={}).status_code == 400
    assert client.post("/tasks", json={"title": "x" * 201}).status_code == 400


def test_not_found(client):
    assert client.put("/tasks/nope", json={"done": True}).status_code == 404
    assert client.delete("/tasks/nope").status_code == 404


def test_metrics_and_headers(client):
    client.get("/health")
    r = client.get("/metrics")
    assert r.status_code == 200 and b"http_requests_total" in r.data
    h = client.get("/health").headers
    assert h["X-Request-ID"] and h["X-Content-Type-Options"] == "nosniff"
    assert h["Cross-Origin-Resource-Policy"] == "same-origin"
