"""One local Codex job against the private sandbox. GET requests only."""

import json
import sys
import time
import uuid
from pathlib import Path

import httpx
from pydantic import SecretStr

from app.agents.intake import digest
from app.config import cfg
from app.database.store import Incident, Session
from app.integrations import github
from app.integrations.reconcile import prompt_token
from app.orchestration.state_machine import move
from app.orchestration.workflow import process
from app.schemas import Input
from app.security.policies import PolicyError, enforce

REPO = "karthikeyanpillai/incidentai-pr-sandbox"
TEST_PATH = "tests/test_pagination.py"


def note(message: str):
    print(message, flush=True)
    with Path("prepare-pagination.log").open("a", encoding="utf8") as log:
        log.write(message + "\n")


def prepare() -> str:
    """Reserve the row immediately so another polling worker cannot take this job."""
    enforce(github.read_only.get() and cfg.github_repo == REPO and cfg.require_human_approval)
    enforce(bool(cfg.github_token.get_secret_value()))
    meta = github.request("GET", "")
    enforce(meta["full_name"] == REPO and meta["private"] and meta["default_branch"] == "main")
    enforce(not meta["archived"] and not meta["disabled"])
    push = meta.get("permissions", {}).get("push")
    note(
        f"Private sandbox REST access confirmed. Reported account push role: {push}. Token writes untested."
    )
    if push is False:
        note("Account push role unavailable. Publication would require further permission review.")
    github.request("GET", "/pulls?state=open&per_page=1")
    base = github.head()
    note("Pull request read access confirmed. Base " + base["sha"])
    data = json.loads(Path("demo/sample_incidents/page.json").read_text(encoding="utf8"))
    data.update(
        title="Sandbox pagination: last item missing",
        repository="https://github.com/" + REPO,
        provider="codex",
        dry_run=False,
        logs="GET /page?start=2 returns HTTP 200 with [] instead of [3]. Starting at 0 should return [1,2,3]. Starting at 3 must still return [].",
    )
    # Mark this candidate as intended for later publication, without enabling HTTP writes.
    previous = cfg.dry_run
    try:
        cfg.dry_run = False
        payload = Input(**data).model_dump()
    finally:
        cfg.dry_run = previous
    with Session() as s:
        run_id = uuid.uuid4().hex
        row = Incident(
            id=run_id,
            fingerprint=digest(run_id + json.dumps(payload, sort_keys=True)),
            created=time.time(),
            job="running",
            data={
                "input": payload,
                "attempt": 0,
                "preflight": {
                    "account_push": push,
                    "pulls_read": True,
                    "writes_tested": False,
                    "base": base["sha"],
                },
            },
        )
        s.add(row)
        move(
            s, row, "RECEIVED", "Intake", "Direct REST read-only preparation", row.data["preflight"]
        )
        note("Incident " + row.id + " started. Running Codex and isolated checks.")
        process(s, row, test_path=TEST_PATH, expected_base=base["sha"])
        s.refresh(row)
        note(row.state + " - " + row.timeline[-1]["message"])
        enforce(
            row.state == "AWAITING_APPROVAL"
            and row.data.get("verified")
            and not row.data.get("approved")
            and not row.job
        )
        enforce(github.head() == base and row.data["ref"] == base)
        note("Verified candidate only. No branch pushed, no PR opened. Awaiting human approval.")
        return row.id


def main():
    if cfg.github_repo != REPO or not cfg.dry_run or not cfg.require_human_approval:
        raise SystemExit(
            "Use the original sandbox workspace with DRY_RUN and REQUIRE_HUMAN_APPROVAL true."
        )
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise SystemExit("Run interactively in PowerShell.")
    guard = github.read_only.set(True)
    try:
        note("Waiting for the session-only token. Pasting is invisible. Press Enter.")
        cfg.github_token = prompt_token()
        prepare()
    except httpx.HTTPStatusError as exc:
        note(f"STOP: GitHub HTTP {exc.response.status_code}. Check token and repository scope.")
        raise SystemExit(1) from None
    except (
        PolicyError,
        ValueError,
        KeyError,
        httpx.RequestError,
        EOFError,
        KeyboardInterrupt,
    ) as exc:
        note(f"STOP: {type(exc).__name__}. No publication attempted.")
        raise SystemExit(1) from None
    finally:
        cfg.github_token = SecretStr("")
        github.read_only.reset(guard)


if __name__ == "__main__":
    main()
