"""Pinned Git trees. No cloning, hook execution or model-selected URLs."""

import base64
import re
from contextvars import ContextVar
from urllib.parse import quote

import httpx

from app.agents.reporter import description
from app.agents.repository import eligible
from app.config import cfg
from app.security.policies import enforce
from app.security.redaction import clean

read_only = ContextVar("github_read_only", default=False)


def request(method: str, path: str, body=None):
    if read_only.get():
        enforce(method == "GET" and body is None)
    headers = {"Accept": "application/vnd.github+json"}
    if token := cfg.github_token.get_secret_value():
        headers["Authorization"] = "Bearer " + token
    r = httpx.request(
        method,
        "https://api.github.com/repos/" + cfg.github_repo + path,
        json=body,
        headers=headers,
        timeout=12,
        trust_env=False,
    )
    r.raise_for_status()
    return r.json()


def issue(number: int):
    result = request("GET", f"/issues/{number}")
    enforce("pull_request" not in result)
    return clean((result["title"] + "\n" + (result["body"] or ""))[:8000])


def head():
    meta = request("GET", "")
    enforce(meta["full_name"] == cfg.github_repo)
    branch = meta["default_branch"]
    commit = request("GET", "/commits/" + quote(branch, safe=""))
    return {
        "repo": cfg.github_repo,
        "base": branch,
        "sha": commit["sha"],
        "tree": commit["commit"]["tree"]["sha"],
    }


def snapshot():
    ref = head()
    return tree_files(ref["tree"]), ref


def tree_files(tree_sha: str) -> dict:
    """Read a bounded Python snapshot from an immutable tree."""
    listing = request("GET", "/git/trees/" + tree_sha + "?recursive=1")
    enforce(not listing["truncated"])
    files = {}
    for entry in listing["tree"]:
        path = entry["path"]
        if not (path.endswith(".py") or path in {"requirements.txt", "pyproject.toml"}):
            continue
        enforce(entry["mode"] == "100644" and entry["size"] <= 30000 and len(files) < 30)
        enforce(eligible(path) or path in {"requirements.txt", "pyproject.toml"})
        blob = request("GET", "/git/blobs/" + entry["sha"])
        files[path] = base64.b64decode(blob["content"]).decode("utf8")
    return files


def publish(row) -> str:
    d = row.data
    ref = d["ref"]
    enforce(
        not cfg.dry_run
        and not d["input"]["dry_run"]
        and d["input"]["repository"] == "https://github.com/" + cfg.github_repo
        and d["input"]["provider"] == "codex"
    )
    enforce(row.state == "AWAITING_APPROVAL" and d.get("approved") and ref == head())
    path = d["analysis"]["file"]
    enforce(d.get("verified") and eligible(path) and "test" not in path.lower())
    test_path = d.get("test_path", "test_incident.py")
    enforce(test_path in {"test_incident.py", "tests/test_pagination.py"})
    enforce(set(d["changes"]) == {path, test_path} and d["changes"][test_path] == d["test"])
    if test_path != "test_incident.py":
        enforce(
            test_path not in d["paths"]
            and d["tests"][-1]["stage"] == "publication_suite"
            and d["tests"][-1]["code"] == 0
        )
    enforce(all(clean(value) == value for value in d["changes"].values()))
    branch = "incidentai/fix-" + row.id
    entries = [
        {"path": path, "mode": "100644", "type": "blob", "content": text}
        for path, text in d["changes"].items()
    ]
    tree = request("POST", "/git/trees", {"base_tree": ref["tree"], "tree": entries})
    title = "Fix " + d["analysis"]["function"] + " · " + row.id
    commit = request(
        "POST", "/git/commits", {"message": title, "tree": tree["sha"], "parents": [ref["sha"]]}
    )
    request("POST", "/git/refs", {"ref": "refs/heads/" + branch, "sha": commit["sha"]})
    pr = request(
        "POST",
        "/pulls",
        {
            "title": title,
            "body": description(row),
            "head": branch,
            "base": ref["base"],
            "draft": True,
        },
    )
    enforce(
        re.fullmatch(
            re.escape("https://github.com/" + cfg.github_repo) + r"/pull/\d+", pr["html_url"]
        )
    )
    return pr["html_url"]
