import hashlib

import pytest
from pydantic import SecretStr

from app.database.store import Incident, Session
from app.integrations import publish_pagination as p
from app.security.policies import PolicyError


@pytest.mark.parametrize("mode", ["new", "partial", "drift", "modified", "unapproved"])
def test_controlled_publication(monkeypatch, mode):
    changes = {"service.py": "fixed", "tests/test_pagination.py": "new"}
    monkeypatch.setattr(
        p, "HASHES", {k: hashlib.sha256(v.encode()).hexdigest() for k, v in changes.items()}
    )
    monkeypatch.setattr(p.cfg, "github_repo", p.REPO)
    monkeypatch.setattr(p.cfg, "github_token", SecretStr("temporary"))
    monkeypatch.setattr(p.cfg, "dry_run", False)
    monkeypatch.setattr(p, "log", lambda text: None)
    ref = {"repo": p.REPO, "sha": p.BASE, "tree": p.TREE, "base": "main"}
    tests = [
        {"stage": stage, "code": int(i == 1)}
        for i, stage in enumerate(
            ["baseline", "regression", "regression", "suite", "ruff", "bandit", "publication_suite"]
        )
    ]
    with Session() as s:
        s.add(
            Incident(
                id=p.ID,
                created=1,
                job="",
                state="AWAITING_APPROVAL",
                timeline=[],
                data={
                    "approval_sha256": p.HASHES,
                    "approved": mode != "unapproved",
                    "verified": True,
                    "ref": ref,
                    "input": {
                        "provider": "codex",
                        "dry_run": False,
                        "repository": "https://github.com/" + p.REPO,
                    },
                    "changes": changes if mode != "modified" else {},
                    "tests": tests,
                },
            )
        )
        s.commit()
    writes = []
    refs = (
        [{"ref": "refs/heads/" + p.BRANCH, "object": {"sha": "abc"}}] if mode == "partial" else []
    )
    prs = []
    pr = {
        "number": 2,
        "draft": True,
        "state": "open",
        "merged": False,
        "html_url": "https://github.com/" + p.REPO + "/pull/2",
        "changed_files": 2,
        "head": {"ref": p.BRANCH, "sha": "abc", "repo": {"full_name": p.REPO}},
        "base": {"ref": "main", "sha": p.BASE, "repo": {"full_name": p.REPO}},
    }

    def fake(method, path, body=None):
        if method == "GET":
            if not path:
                return {"full_name": p.REPO, "private": True, "archived": False}
            if path.startswith("/pulls?"):
                return prs
            if path.startswith("/git/matching-refs/"):
                return refs
            if path == "/pulls/2":
                return pr
            assert path.startswith("/commits/")
            return {
                "sha": "abc",
                "parents": [{"sha": p.BASE}],
                "commit": {"tree": {"sha": "new"}},
                "files": [
                    {"filename": k, "status": "modified" if k == "service.py" else "added"}
                    for k in changes
                ],
            }
        assert method == "POST"
        writes.append(path)
        if path == "/git/refs":
            assert body["ref"] == "refs/heads/" + p.BRANCH
            refs.append({"ref": body["ref"], "object": {"sha": "abc"}})
        if path == "/pulls":
            assert body["draft"] and body["base"] == "main" and body["head"] == p.BRANCH
            prs.append(pr)
            return pr
        return {"sha": "abc"}

    monkeypatch.setattr(p.github, "request", fake)
    monkeypatch.setattr(p.github, "head", lambda: ref if mode != "drift" else {})
    monkeypatch.setattr(p.github, "tree_files", lambda sha: changes if sha == "new" else {})
    if mode in ("drift", "modified", "unapproved"):
        with pytest.raises(PolicyError):
            p.publish()
        assert writes == []
    else:
        assert p.publish() == 2
        assert p.publish() == 2
        assert writes == (
            ["/pulls"]
            if mode == "partial"
            else ["/git/trees", "/git/commits", "/git/refs", "/pulls"]
        )
