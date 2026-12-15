"""Read-only reconciliation of published draft PRs with approved local repairs."""

import getpass
import json
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import SecretStr

from app.agents import verifier
from app.config import cfg
from app.database.store import Incident, Session
from app.integrations import github
from app.security.policies import PolicyError, enforce
from app.security.sandbox import IsolationError

_log = ContextVar("verification_log", default=None)


def progress(stage: str):
    """Emit only controlled labels and counts, never headers, bodies or exceptions."""
    path = _log.get()
    if path is not None:
        line = f"{datetime.now(UTC).isoformat()} {stage}"
        with path.open("a", encoding="utf8") as stream:
            stream.write(line + "\n")
        print(line, flush=True)


def record(session, row, info: dict, message: str):
    """Append an observation without changing resolution time or requeueing publication."""
    enforce(
        row.state == "COMPLETED"
        and not row.job
        and row.data.get("verified")
        and row.data.get("approved")
    )
    enforce(row.data.get("pr", info["url"]) == info["url"])
    event = {
        "incident_id": row.id,
        "previous": row.state,
        "state": row.state,
        "agent": "GitHub reconciliation",
        "timestamp": datetime.now(UTC).isoformat(),
        "message": message,
        "duration_s": info.get("duration_s", 0),
        "error": None,
        "evidence": {k: v for k, v in info.items() if k != "checks"},
    }
    row.data = {**row.data, "pr": info["url"], "github_sync": info}
    row.timeline = [*row.timeline, event]
    session.commit()


def validate_pr(row, number: int) -> dict:
    """Require the exact same-repository draft and an unchanged base and head."""
    pin = row.data["github_sync"]
    repo = cfg.github_repo
    enforce(number > 0 and repo == pin["repo"] and pin["number"] == number)
    expected = f"https://github.com/{repo}/pull/{number}"
    enforce(pin["url"] == expected and row.data["pr"] == expected)
    progress("Reading PR via GitHub REST")
    pr = github.request("GET", f"/pulls/{number}")
    progress("Validating draft status, repository, branches and pinned commits")
    enforce(pr["number"] == number and pr["html_url"] == expected and pr["state"] == "open")
    enforce(pr["draft"] is True and pr["merged"] is False and pr["changed_files"] == 2)
    for side, branch in (("base", "main"), ("head", "incidentai/fix-" + row.id)):
        ref = pr[side]
        enforce(
            ref["repo"]["full_name"] == repo and ref["ref"] == branch and ref["sha"] == pin[side]
        )
    return pr


def read_snapshot(row, number: int) -> tuple[dict, dict]:
    pin = row.data["github_sync"]
    validate_pr(row, number)
    progress("Reading main and checking baseline files")
    before, ref = github.snapshot()
    enforce(ref["base"] == "main" and ref["sha"] == pin["base"])
    enforce(set(before) == set(row.data["paths"]))
    path = row.data["analysis"]["file"]
    changes = row.data["changes"]
    test_path = row.data.get("test_path", "test_incident.py")
    enforce(
        test_path in {"test_incident.py", "tests/test_pagination.py"} and test_path not in before
    )
    enforce(set(changes) == {path, test_path} and changes[test_path] == row.data["test"])
    enforce(
        before[path].count(row.data["before"]) == 1
        and before[path].replace(row.data["before"], row.data["after"]) == changes[path]
    )
    progress("Comparing the two PR paths, parent commit and repaired tree")
    files = github.request("GET", f"/pulls/{number}/files")
    enforce(
        len(files) == 2
        and {f["filename"]: f["status"] for f in files} == {path: "modified", test_path: "added"}
    )
    head = github.request("GET", "/commits/" + pin["head"])
    enforce(head["sha"] == pin["head"] and [p["sha"] for p in head["parents"]] == [pin["base"]])
    after = github.tree_files(head["commit"]["tree"]["sha"])
    enforce(after == {**before, **changes})
    return before, after


def replay(before: dict, after: dict) -> list:
    created = set(after) - set(before)
    enforce(len(created) == 1)
    test_path = created.pop()
    enforce(test_path in {"test_incident.py", "tests/test_pagination.py"})
    isolated = after.copy()
    isolated["test_incident.py"] = isolated.pop(test_path)
    progress("Docker baseline")
    baseline = verifier.run("baseline", before)
    enforce(verifier.passed(baseline))
    progress("Docker regression against original source")
    red = verifier.run("regression", {**before, "test_incident.py": after[test_path]})
    enforce(verifier.reproduced(red))
    progress("Docker patched regression, full suite, Ruff and Bandit")
    green = verifier.verify(isolated)
    for check in green:
        progress(f"{check['stage']} exit {check['code']}")
    enforce([r["stage"] for r in green] == ["regression", "suite", "ruff", "bandit"])
    enforce(
        all(map(verifier.passed, green))
        and verifier.count(green[1]) >= verifier.count(baseline) + 1
    )
    if test_path != "test_incident.py":
        progress("Testing the exact published layout")
        final = verifier.run("baseline", after)
        final["stage"] = "publication_suite"
        enforce(verifier.passed(final) and verifier.count(final) >= verifier.count(baseline) + 1)
        green.append(final)
    return [baseline, red, *green]


def reconcile(incident_id: str, number: int) -> dict:
    import time

    start = time.monotonic()
    enforce(
        cfg.dry_run and cfg.require_human_approval and bool(cfg.github_token.get_secret_value())
    )
    with Session() as s:
        row = s.get(Incident, incident_id)
        enforce(
            row is not None
            and row.state == "COMPLETED"
            and row.data.get("approved")
            and row.data.get("verified")
            and not row.job
        )
        before, after = read_snapshot(row, number)
        pin = {k: row.data["github_sync"][k] for k in ("url", "repo", "number", "base", "head")}
        info = {
            **pin,
            "status": "rest_matched",
            "checked_at": datetime.now(UTC).isoformat(),
            "duration_s": round(time.monotonic() - start, 3),
        }
        record(
            s,
            row,
            info,
            "Direct REST readback matched the open draft and verified files. Docker replay pending.",
        )
        checks = replay(before, after)
        validate_pr(row, number)
        info = {
            **info,
            "status": "replayed",
            "checks": checks,
            "checked_at": datetime.now(UTC).isoformat(),
            "duration_s": round(time.monotonic() - start, 3),
        }
        record(s, row, info, "Direct REST and isolated verification passed. Draft unmerged.")
        return info


def prompt_token() -> SecretStr:
    """Reject a failed paste or copied command before sending anything to GitHub."""
    for _ in range(3):
        value = getpass.getpass("Fine-grained GitHub token (hidden): ").strip()
        if re.fullmatch(r"github_pat_[A-Za-z0-9_]{30,}", value):
            return SecretStr(value)
        progress(
            "Paste did not look like a fine-grained token. Copy the full github_pat_ value using GitHub's Copy button, then right-click in the terminal to paste."
        )
    raise ValueError("Invalid token format")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python -m app.integrations.reconcile INCIDENT_ID PR_NUMBER")
    _log.set(Path("verify-pr1.log"))
    progress("Verifier started in read-only mode")

    def fail(message):
        progress("STOP: " + message)
        raise SystemExit(1)

    if not cfg.github_token.get_secret_value():
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            fail("Open an interactive PowerShell window to enter the token.")
        progress("Waiting for private token input. Pasted text will stay invisible. Press Enter.")
        try:
            cfg.github_token = prompt_token()
        except ValueError:
            fail("Token format check failed. No request sent.")
        except (EOFError, KeyboardInterrupt):
            fail("Token entry cancelled.")
    token = cfg.github_token.get_secret_value()
    if not token or not token.isascii() or any(c.isspace() for c in token):
        fail("Missing or malformed token. Paste only the token value.")
    progress("Checking local approval, configuration and incident record")
    try:
        result = reconcile(sys.argv[1], int(sys.argv[2]))
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        hint = {
            401: "Token invalid or expired.",
            403: "Check read permissions or rate limits.",
            404: "Check repository selection and private PR access.",
        }
        fail(f"GitHub HTTP {code}. " + hint.get(code, "Check GitHub availability."))
    except httpx.RequestError:
        fail("Direct GitHub connection failed. Check DNS, HTTPS and network access.")
    except IsolationError:
        fail("Docker isolation unavailable. Check the runner image and daemon.")
    except (PolicyError, KeyError, TypeError, ValueError):
        fail("Data or verification mismatch at the preceding stage. No publication allowed.")
    progress("PASS: REST matched, Docker replay passed, dashboard record saved. Draft unmerged.")
    print(json.dumps({k: v for k, v in result.items() if k != "checks"}, indent=2))


if __name__ == "__main__":
    main()
