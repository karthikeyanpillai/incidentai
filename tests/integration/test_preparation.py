import json
import secrets
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.agents import repository, verifier
from app.config import cfg
from app.database.store import Incident, Session
from app.integrations import github
from app.integrations import prepare_pagination as prepare
from app.providers.codex import CodexProvider
from app.providers.mock import MockProvider
from app.security.policies import PolicyError


@pytest.mark.parametrize("verb", ["POST", "PATCH", "PUT", "DELETE"])
def test_preparation_disallows_writes(verb, monkeypatch):
    guard = github.read_only.set(True)
    monkeypatch.setattr(github.httpx, "request", lambda *a, **kw: pytest.fail("Transport reached"))
    try:
        with pytest.raises(PolicyError):
            github.request(verb, "/pulls")
    finally:
        github.read_only.reset(guard)


def test_preparation_approval_gate(monkeypatch):
    monkeypatch.setattr(cfg, "github_repo", prepare.REPO)
    monkeypatch.setattr(cfg, "github_token", SecretStr(secrets.token_hex()))
    monkeypatch.setattr(prepare, "note", lambda message: None)

    def get(method, path):
        assert method == "GET"
        if path == "":
            return {
                "private": True,
                "full_name": prepare.REPO,
                "default_branch": "main",
                "archived": False,
                "disabled": False,
                "permissions": {"push": True},
            }
        assert path.startswith("/pulls?")
        return []

    ref = {"sha": "a" * 40, "base": "main", "tree": "tree", "repo": prepare.REPO}
    monkeypatch.setattr(github, "request", get)
    monkeypatch.setattr(github, "head", lambda: ref)
    monkeypatch.setattr(github, "snapshot", lambda: (repository.demo_files(), ref))

    def fake(self, schema, ctx):
        data = json.loads(Path("demo/sample_incidents/page.json").read_text())
        return MockProvider().generate(schema, {**ctx, "incident": data})

    monkeypatch.setattr(CodexProvider, "generate", fake)

    def check(stage, files):
        red = stage == "regression" and "return items[start:-1]" in files["service.py"]
        output = (
            "E   assert [] == [3]\nFAILED test_incident.py::test_incident\n1 failed"
            if red
            else "6 passed"
            if stage == "suite" or prepare.TEST_PATH in files
            else "5 passed"
        )
        return {"stage": stage, "code": int(red), "output": output, "duration_s": 0.1}

    monkeypatch.setattr(verifier, "run", check)
    guard = github.read_only.set(True)
    try:
        incident = prepare.prepare()
    finally:
        github.read_only.reset(guard)
    with Session() as s:
        row = s.get(Incident, incident)
        assert row.state == "AWAITING_APPROVAL" and not row.data["approved"] and not row.job
        assert set(row.data["changes"]) == {"service.py", prepare.TEST_PATH}
        assert row.data["tests"][-1]["stage"] == "publication_suite"
        assert cfg.dry_run and not row.data["preflight"]["writes_tested"]
