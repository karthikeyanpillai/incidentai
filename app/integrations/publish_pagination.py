"""Publish only the explicitly approved sandbox repair. Never update or merge a ref."""

import hashlib
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

import httpx
from pydantic import SecretStr

from app.config import cfg
from app.database.store import Incident, Session
from app.integrations import github, reconcile
from app.orchestration.state_machine import move
from app.security.policies import PolicyError, enforce
from app.security.sandbox import IsolationError

ID = "528b562bc0434472adae85abe0d54f97"
REPO = "karthikeyanpillai/incidentai-pr-sandbox"
BRANCH = "incidentai/fix-" + ID
BASE = "4fd4820182ac5cb9ad56c1cf9029158787bd4f0b"
TREE = "057bb68e9c523d144fef115957dfb2fdfff949f5"
HASHES = {
    "service.py": "17ef3c60858f6e6522f4616b86152914559b4a42e70148f012399086d8de00a7",
    "tests/test_pagination.py": "da1cab47575e4a9d317b7a3cfbf39279d848c42cd66c14772e923cdb307edaca",
}
TITLE = "Include the final item in paginated results"
BODY = """## Fix pagination at the end of the list

The slice in `service.py` stopped at index -1, excluding the last item. Removing the stop index keeps the remaining items. A regression in `tests/test_pagination.py` checks that `GET /page?start=2` returns HTTP 200 and `[3]` instead of `[]`.

## Verification

- The five baseline tests passed. The new assertion failed against the original implementation.
- The repaired regression passed, and the six-test suite passed in both the isolated and intended file layouts.
- Ruff and Bandit passed.

IncidentAI ran these checks in Docker against a Python snapshot. Review the boundary behavior before merging. The regression covers the last valid index.

Incident ID: 528b562bc0434472adae85abe0d54f97"""


def log(text):
    print(text, flush=True)
    with Path("publish-pagination.log").open("a", encoding="utf8") as f:
        f.write(datetime.now(UTC).isoformat() + " " + text + "\n")


def candidate(row):
    enforce(
        row is not None
        and row.id == ID
        and row.state in {"AWAITING_APPROVAL", "PR_CREATED", "COMPLETED"}
        and not row.job
    )
    d = row.data
    enforce(d.get("approved") and d.get("verified") and d.get("approval_sha256") == HASHES)
    enforce(
        d["input"]["repository"] == "https://github.com/" + REPO
        and not d["input"]["dry_run"]
        and d["input"]["provider"] == "codex"
    )
    enforce(d["ref"] == {"repo": REPO, "sha": BASE, "tree": TREE, "base": "main"})
    enforce({k: hashlib.sha256(v.encode()).hexdigest() for k, v in d["changes"].items()} == HASHES)
    enforce(
        [(t["stage"], t["code"]) for t in d["tests"]]
        == [
            ("baseline", 0),
            ("regression", 1),
            ("regression", 0),
            ("suite", 0),
            ("ruff", 0),
            ("bandit", 0),
            ("publication_suite", 0),
        ]
    )
    return d


def publish():
    enforce(
        cfg.github_repo == REPO
        and cfg.require_human_approval
        and not cfg.dry_run
        and bool(cfg.github_token.get_secret_value())
    )
    with Session() as session:
        row = session.get(Incident, ID)
        d = candidate(row)
        log("Checking private sandbox access and pinned main commit")
        meta = github.request("GET", "")
        enforce(
            meta["full_name"] == REPO
            and meta["private"]
            and not meta["archived"]
            and meta.get("permissions", {}).get("push") is not False
        )
        enforce(github.head() == d["ref"])
        prs = github.request(
            "GET",
            "/pulls?" + urlencode({"state": "all", "head": REPO.split("/")[0] + ":" + BRANCH}),
        )
        refs = github.request("GET", "/git/matching-refs/heads/" + BRANCH)
        enforce(len(prs) <= 1 and len(refs) <= 1)
        if refs:
            enforce(refs[0]["ref"] == "refs/heads/" + BRANCH)
            sha = refs[0]["object"]["sha"]
        else:
            enforce(not prs and row.state == "AWAITING_APPROVAL")
            log("Creating approved Git tree and commit")
            entries = [
                {"path": path, "mode": "100644", "type": "blob", "content": text}
                for path, text in d["changes"].items()
            ]
            tree = github.request("POST", "/git/trees", {"base_tree": TREE, "tree": entries})
            sha = github.request(
                "POST", "/git/commits", {"message": TITLE, "parents": [BASE], "tree": tree["sha"]}
            )["sha"]
            enforce(github.head() == d["ref"])
            log("Creating dedicated branch")
            github.request("POST", "/git/refs", {"ref": "refs/heads/" + BRANCH, "sha": sha})
        commit = github.request("GET", "/commits/" + BRANCH.replace("/", "%2F"))
        enforce(commit["sha"] == sha and [p["sha"] for p in commit["parents"]] == [BASE])
        files = commit["files"]
        enforce(
            len(files) == 2
            and {f["filename"]: f["status"] for f in files}
            == {"service.py": "modified", "tests/test_pagination.py": "added"}
        )
        enforce(
            github.tree_files(commit["commit"]["tree"]["sha"])
            == {**github.tree_files(TREE), **d["changes"]}
        )
        enforce(github.head() == d["ref"])
        if not prs:
            enforce(row.state == "AWAITING_APPROVAL")
            log("Creating draft pull request against main")
            prs = [
                github.request(
                    "POST",
                    "/pulls",
                    {"head": BRANCH, "base": "main", "draft": True, "title": TITLE, "body": BODY},
                )
            ]
        number = prs[0]["number"]
        enforce(isinstance(number, int) and number > 1)
        url = f"https://github.com/{REPO}/pull/{number}"
        pin = {
            "repo": REPO,
            "number": number,
            "base": BASE,
            "head": sha,
            "url": url,
            "status": "linked",
        }
        if row.state == "AWAITING_APPROVAL":
            row.data = {**row.data, "github_sync": pin, "pr": url}
            reconcile.validate_pr(row, number)
            move(session, row, "PR_CREATED", "GitHub", "Direct REST draft confirmed", pin)
        else:
            enforce(row.data["pr"] == url and row.data["github_sync"]["head"] == sha)
            reconcile.validate_pr(row, number)
        if row.state == "PR_CREATED":
            move(session, row, "COMPLETED", "Reporter", "Draft ready for review", job="")
        log("Draft confirmed: " + url)

    return number


def main():
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise SystemExit("Use interactive PowerShell.")
    log("Waiting for a private sandbox token. Paste, then press Enter.")
    try:
        cfg.github_token = reconcile.prompt_token()
        enforce(sys.argv[1:] == ["--publish-approved", ID] and cfg.dry_run)
        cfg.dry_run = False
        try:
            number = publish()
        finally:
            cfg.dry_run = True
        reconcile.reconcile(ID, number)
        log("PASS: published files and Docker replay verified; draft remains unmerged.")
    except httpx.HTTPStatusError as exc:
        log(
            f"STOP: GitHub HTTP {exc.response.status_code} {exc.request.method} {exc.request.url.path}. Check token scope and repository selection."
        )
        raise SystemExit(1) from None
    except (
        ValueError,
        KeyError,
        TypeError,
        PolicyError,
        IsolationError,
        httpx.RequestError,
        EOFError,
        KeyboardInterrupt,
    ) as exc:
        log("STOP: " + type(exc).__name__ + ". Inspect the last completed stage before retrying.")
        raise SystemExit(1) from None
    finally:
        cfg.github_token = SecretStr("")


if __name__ == "__main__":
    main()
