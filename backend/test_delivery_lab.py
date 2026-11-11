from fastapi.testclient import TestClient

from delivery_lab import app


def test_deployed_endpoint_computes_the_actual_domain_rule(monkeypatch):
    monkeypatch.setenv("LAB_RELEASE", "v1")
    with TestClient(app) as client:
        assert client.post("/evaluate", json={"wave_percent": 10}).json()["evaluation"]["allowed"] is True
        assert client.post("/evaluate", json={"wave_percent": 50}).json()["evaluation"]["allowed"] is False
        assert client.post("/evaluate", json={"wave_percent": 101}).status_code == 422


def test_canary_health_does_not_prove_business_readiness(monkeypatch):
    monkeypatch.setenv("LAB_RELEASE", "broken-canary")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/evaluate", json={"wave_percent": 10}).status_code == 503