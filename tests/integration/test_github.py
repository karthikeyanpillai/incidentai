import base64
from types import SimpleNamespace

import httpx
import pytest

from app.config import cfg
from app.integrations import github
from app.security.policies import PolicyError


@pytest.mark.parametrize("code", [403, 429])
def test_denied(code, monkeypatch):
    monkeypatch.setattr(
        httpx,
        "request",
        lambda *a, **k: httpx.Response(
            code, request=httpx.Request("GET", "https://api.github.com")
        ),
    )
    with pytest.raises(httpx.HTTPStatusError):
        github.head()


def test_snapshot_publish(monkeypatch):
    history = []

    def request(method, path, body=None):
        history.append((method, path, body))
        return {
            "": {"default_branch": "main", "full_name": cfg.github_repo},
            "/commits/main": {"sha": "abc", "commit": {"tree": {"sha": "t"}}},
            "/git/trees/t?recursive=1": {
                "truncated": False,
                "tree": [{"path": "service.py", "mode": "100644", "size": 5, "sha": "file"}],
            },
            "/git/blobs/file": {"content": base64.b64encode(b"a=1").decode()},
            "/issues/123": {"title": "Bug", "body": "broken"},
            "/git/trees": {"sha": "updated"},
            "/git/commits": {"sha": "new"},
            "/git/refs": {},
            "/pulls": {"html_url": "https://github.com/example/safe/pull/2"},
        }[path]

    monkeypatch.setattr(github, "request", request)
    files, ref = github.snapshot()
    assert files == {"service.py": "a=1"} and "broken" in github.issue(123)
    row = SimpleNamespace(
        id="id",
        state="AWAITING_APPROVAL",
        data={
            "approved": True,
            "verified": True,
            "ref": ref,
            "changes": {**files, "test_incident.py": "test"},
            "test": "test",
            "input": {
                "provider": "codex",
                "dry_run": False,
                "repository": "https://github.com/example/safe",
                "title": "Issue",
            },
            "analysis": {"function": "discount", "file": "service.py", "hypothesis": "wrong"},
            "tests": [],
            "explanation": "adjust",
        },
    )
    with pytest.raises(PolicyError):
        github.publish(row)
    monkeypatch.setattr(cfg, "dry_run", False)
    assert github.publish(row).endswith("/2")
    assert history[-1][2]["draft"] and history[-1][2]["head"] == "incidentai/fix-id"
    assert [p for m, p, b in history if m == "POST"] == [
        "/git/trees",
        "/git/commits",
        "/git/refs",
        "/pulls",
    ]
