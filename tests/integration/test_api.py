import hmac
import json
import secrets
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.agents import verifier
from app.config import cfg
from app.database.store import Incident, Session
from app.main import app
from app.orchestration.worker import once
from app.providers.codex import CodexProvider
from app.security.sandbox import IsolationError

client = TestClient(app, headers={"X-API-Key": cfg.app_api_key.get_secret_value()})
base = "/api/v1/incidents"
payload = json.loads(Path("demo/sample_incidents/discount.json").read_text())


def submit():
    response = client.post(base, json=payload)
    assert response.status_code == 202, response.text
    return base + "/" + response.json()["id"]


def test_api():
    assert TestClient(app).get(base).status_code == 401
    assert client.post(base, json={}).status_code == 422
    assert client.post(base, json={"logs": "x" * 70000}).status_code == 413
    assert client.post(base, json={**payload, "repository": "http://localhost"}).status_code == 422
    path = submit()
    assert submit() == path
    assert len(client.get(base).json()) == 1
    assert client.get(base + "/missing").status_code == 404
    assert client.get(path).headers["x-request-id"]
    assert client.post(path + "/approve").status_code == 409
    assert client.post(path + "/cancel").json()["state"] == "CANCELLED"
    assert not once()


def test_hook(monkeypatch):
    secret = secrets.token_hex()
    monkeypatch.setattr(cfg, "github_webhook_secret", SecretStr(secret))
    url = "/api/v1/webhooks/github"
    assert client.post(url).status_code == 401
    raw = json.dumps(
        {
            "action": "opened",
            "repository": {"full_name": cfg.github_repo},
            "issue": {"title": "test", "number": 42},
        }
    ).encode()
    headers = {
        "x-hub-signature-256": "sha256=" + hmac.digest(secret.encode(), raw, "sha256").hex(),
        "x-github-event": "issues",
        "x-github-delivery": "a",
    }
    a, b = [client.post(url, content=raw, headers=headers) for _ in range(2)]
    assert a.status_code == 202 and a.json() == b.json()
    assert len(client.get(base).json()) == 1
    assert client.post(url, content=raw + b" ", headers=headers).status_code == 401


def result(stage, code=0):
    return {
        "stage": stage,
        "duration_s": 1,
        "code": code,
        "output": ("2 passed" if stage == "suite" else "1 passed")
        if code == 0
        else "E   assert 80 == 20\nFAILED test_incident.py::test_incident\n1 failed",
    }


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.setattr(
        verifier, "run", lambda stage, files: result(stage, int(stage == "regression"))
    )


@pytest.mark.parametrize("verb", ["approve", "cancel"])
def test_review(verb, runner, monkeypatch):
    monkeypatch.setattr(
        verifier,
        "verify",
        lambda files: [result(k) for k in ["regression", "suite", "ruff", "bandit"]],
    )
    path = submit()
    assert once()
    assert client.get(path).json()["state"] == "AWAITING_APPROVAL"
    for section in ["diff", "timeline", "analysis", "tests"]:
        assert client.get(path + "/" + section).json()
    assert client.get("/api/v1/metrics").json()["verified"] == 1
    assert client.post(path + "/" + verb).json()["state"] == (
        "COMPLETED" if verb == "approve" else "CANCELLED"
    )
    assert client.post(path + "/approve").status_code == 409


def test_limit(runner):
    path = submit()
    once()
    row = client.get(path).json()
    assert row["state"] == "VERIFICATION_FAILED" and row["data"]["attempt"] == 3
    assert sum(e["state"] == "RETRYING" for e in row["timeline"]) == 2
    assert client.post(path + "/approve").status_code == 409
    assert client.post(path + "/retry").json()["state"] == "RECEIVED"


@pytest.mark.parametrize(
    "failure", ["sandbox", "expired", "missing", "timeout", "badtest", "security"]
)
def test_errors(failure, monkeypatch):
    def fail(*args):
        if failure == "sandbox":
            raise IsolationError()
        if failure == "missing":
            raise FileNotFoundError()
        raise subprocess.TimeoutExpired("codex", 10)

    if failure in {"missing", "timeout"}:
        monkeypatch.setattr(CodexProvider, "generate", fail)
        path = base + "/" + client.post(base, json={**payload, "provider": "codex"}).json()["id"]
    else:
        path = submit()
    monkeypatch.setattr(verifier, "run", fail)
    if failure == "security":
        monkeypatch.setattr(verifier, "verify", lambda files: [result("bandit", 1)])
    if failure == "expired":
        with Session() as s:
            row = s.get(Incident, path.split("/")[-1])
            row.job = "running"
            s.commit()
    if failure in {"badtest", "security"}:
        monkeypatch.setattr(
            verifier,
            "run",
            lambda stage, files: result(
                stage, int(failure == "security" and stage == "regression")
            ),
        )
    once()
    assert client.get(path).json()["state"] in {
        "NEEDS_HUMAN_REVIEW",
        "FAILED",
        "REPRODUCTION_FAILED",
        "SECURITY_CHECK_FAILED",
    }
    assert client.post(path + "/approve").status_code == 409
