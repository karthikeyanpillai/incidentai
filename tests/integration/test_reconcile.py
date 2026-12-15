"""Exercise the HTTPX boundary without a GitHub credential or remote writes."""

import base64
import json
import secrets
from copy import deepcopy
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from app.agents.repository import demo_files
from app.config import cfg
from app.database.store import Incident, Session
from app.integrations import reconcile as sync
from app.security.policies import PolicyError
from app.security.sandbox import IsolationError


@pytest.fixture
def fixture(monkeypatch):
    example = json.loads(Path("docs/evidence/codex-discount.json").read_text(encoding="utf8"))
    row = Incident(**example, job="", fingerprint="local")
    row.state = "COMPLETED"
    row.data = {**row.data, "approved": True}
    repo = cfg.github_repo
    monkeypatch.setattr(cfg, "github_token", SecretStr(secrets.token_urlsafe()))
    pin = {
        "repo": repo,
        "number": 1,
        "base": "a" * 40,
        "head": "b" * 40,
        "url": f"https://github.com/{repo}/pull/1",
        "status": "linked",
    }
    with Session() as session:
        session.add(row)
        sync.record(session, row, pin, "Local link")
    base = demo_files()
    head = {**base, **row.data["changes"]}
    replies = {
        "": {"default_branch": "main", "full_name": repo},
        "/pulls/1": {
            "number": 1,
            "html_url": pin["url"],
            "state": "open",
            "draft": True,
            "merged": False,
            "changed_files": 2,
            "base": {"ref": "main", "sha": pin["base"], "repo": {"full_name": repo}},
            "head": {
                "ref": "incidentai/fix-" + row.id,
                "sha": pin["head"],
                "repo": {"full_name": repo},
            },
        },
        "/pulls/1/files": [
            {"filename": "service.py", "status": "modified"},
            {"filename": "test_incident.py", "status": "added"},
        ],
        "/commits/main": {"sha": pin["base"], "commit": {"tree": {"sha": "old"}}},
        "/commits/" + pin["head"]: {
            "sha": pin["head"],
            "parents": [{"sha": pin["base"]}],
            "commit": {"tree": {"sha": "new"}},
        },
    }
    for tree, files in (("old", base), ("new", head)):
        entries = []
        for i, (name, content) in enumerate(files.items()):
            sha = tree + str(i)
            entries.append({"mode": "100644", "size": len(content), "path": name, "sha": sha})
            replies["/git/blobs/" + sha] = {"content": base64.b64encode(content.encode()).decode()}
        replies["/git/trees/" + tree] = {"tree": entries, "truncated": False}

    def respond(req):
        assert req.method == "GET" and req.url.host == "api.github.com"
        assert req.headers["Authorization"] == "Bearer " + cfg.github_token.get_secret_value()
        key = req.url.path.removeprefix("/repos/" + repo)
        return httpx.Response(200, json=replies[key]) if key in replies else httpx.Response(403)

    transport = httpx.MockTransport(respond)

    def send(method, url, **kwargs):
        assert kwargs.pop("trust_env") is False
        with httpx.Client(transport=transport) as client:
            return client.request(method, url, **kwargs)

    monkeypatch.setattr(httpx, "request", send)
    checks = deepcopy(row.data["tests"])
    monkeypatch.setattr(sync.verifier, "run", lambda stage, files: checks.pop(0))
    monkeypatch.setattr(sync.verifier, "verify", lambda files: checks)
    return row, replies


def test_reconciliation(fixture):
    row, _ = fixture
    info = sync.reconcile(row.id, 1)
    assert info["status"] == "replayed" and len(info["checks"]) == 6
    with Session() as s:
        refreshed = s.get(Incident, row.id)
        assert refreshed.data["updated"] == row.data["updated"]
        assert refreshed.data["github_sync"] == info
        assert refreshed.state == "COMPLETED" and not refreshed.job


@pytest.mark.parametrize("problem", ["merged", "fork", "drift", "tamper", "denied", "docker"])
def test_blocked(fixture, problem, monkeypatch):
    row, replies = fixture
    pr = replies["/pulls/1"]
    expected = PolicyError
    if problem == "merged":
        pr["merged"] = True
    if problem == "fork":
        pr["head"]["repo"]["full_name"] = "other/fork"
    if problem == "drift":
        pr["base"]["sha"] = "changed"
    if problem == "tamper":
        replies["/git/blobs/new0"]["content"] = "YWJj"
    if problem == "denied":
        replies.pop("/pulls/1")
        expected = httpx.HTTPStatusError
    if problem == "docker":

        def unavailable(*args):
            raise IsolationError()

        monkeypatch.setattr(sync.verifier, "run", unavailable)
        expected = IsolationError
    with pytest.raises(expected):
        sync.reconcile(row.id, 1)
    with Session() as s:
        assert s.get(Incident, row.id).data["github_sync"]["status"] == (
            "rest_matched" if problem == "docker" else "linked"
        )


@pytest.mark.parametrize("denied", [True, False])
def test_cli_diagnostics(fixture, monkeypatch, tmp_path, capsys, denied):
    from contextvars import ContextVar

    row, replies = fixture
    monkeypatch.setattr(sync, "_log", ContextVar("test_log", default=None))
    monkeypatch.setattr(sync.sys, "argv", ["reconcile", row.id, "1"])
    monkeypatch.chdir(tmp_path)
    if denied:
        replies.pop("/pulls/1")
        with pytest.raises(SystemExit) as error:
            sync.main()
        assert error.value.code == 1
    else:
        sync.main()
    log = (tmp_path / "verify-pr1.log").read_text()
    assert ("GitHub HTTP 403" if denied else "PASS: REST matched") in log
    assert cfg.github_token.get_secret_value() not in log + capsys.readouterr().out


def test_hidden_input_retries_failed_paste(monkeypatch, capsys):
    value = "github_pat_" + secrets.token_hex(24)
    answers = iter(["\x16", "github_pat_incomplete", value])
    monkeypatch.setattr(sync.getpass, "getpass", lambda _: next(answers))
    assert sync.prompt_token().get_secret_value() == value
    assert value not in capsys.readouterr().out


@pytest.mark.parametrize("count", [5, 6])
def test_pagination_replay_requires_final_layout(monkeypatch, count):
    before = {"service.py": "before"}
    after = {"service.py": "after", "tests/test_pagination.py": "regression"}

    def run(stage, files):
        if stage == "regression":
            assert files == {**before, "test_incident.py": "regression"}
            return {
                "stage": stage,
                "code": 1,
                "output": "E   assert [] == [3]\nFAILED test_incident.py::test_incident\n1 failed",
            }
        assert files in (before, after)
        return {"stage": stage, "code": 0, "output": f"{5 if files == before else count} passed"}

    def verify(files):
        assert files == {"service.py": "after", "test_incident.py": "regression"}
        return [
            {"stage": stage, "code": 0, "output": "6 passed"}
            for stage in ("regression", "suite", "ruff", "bandit")
        ]

    monkeypatch.setattr(sync.verifier, "run", run)
    monkeypatch.setattr(sync.verifier, "verify", verify)
    if count == 5:
        with pytest.raises(PolicyError):
            sync.replay(before, after)
    else:
        assert sync.replay(before, after)[-1]["stage"] == "publication_suite"
