import time

from sqlalchemy.orm.exc import StaleDataError

from app.agents import intake, repair, repository, root_cause, test_generator, verifier
from app.config import cfg
from app.integrations import github
from app.orchestration.state_machine import move
from app.providers.base import Provider
from app.providers.codex import CodexProvider
from app.providers.local import LocalModelProvider
from app.providers.mock import MockProvider
from app.security.policies import PolicyError, enforce
from app.security.sandbox import IsolationError


def process(s, row, *, test_path="test_incident.py", expected_base=None):
    """A stale writer loses its lease on cancellation or concurrent intervention."""
    incident = row.data["input"].copy()
    provider: Provider = MockProvider() if incident["provider"] == "mock" else CodexProvider()

    def record(state, agent, message, evidence=None, **updates):
        move(s, row, state, agent, message, evidence, **updates)

    def usage(start):
        return {
            "provider": incident["provider"],
            "latency_s": round(time.monotonic() - start, 3),
            "usage": getattr(provider, "usage", None),
        }

    try:
        if row.state == "AWAITING_APPROVAL":
            enforce(row.data.get("approved") and row.data.get("verified"))
            url = github.publish(row)
            record("PR_CREATED", "GitHub", "Draft created", pr=url)
            return record("COMPLETED", "Reporter", "Draft ready", job="")
        record(
            "VALIDATED",
            "Intake",
            "Input normalized",
            tests=[],
            attempt=0,
            verified=False,
            approved=False,
        )
        if incident.get("issue"):
            incident["description"] = github.issue(incident["issue"])
        summary = LocalModelProvider().summarize(incident) if cfg.local_model_enabled else ""
        record(
            "TRIAGED", "Intake", "Classified", severity=intake.severity(incident), summary=summary
        )
        record("ANALYZING", "Repository", "Collecting source and tests")
        if incident["repository"] == "demo":
            files, ref = repository.demo_files(), {}
        else:
            enforce(
                incident["repository"] == "https://github.com/" + cfg.github_repo
                and incident["provider"] == "codex"
            )
            files, ref = github.snapshot()
            if expected_base:
                enforce(ref["sha"] == expected_base and ref["base"] == "main")
        ctx = repository.inspect(files, incident)
        start = time.monotonic()
        analysis = root_cause.analyze(provider, ctx).model_dump()
        ctx["analysis"] = analysis
        record(
            "ROOT_CAUSE_IDENTIFIED",
            "Analysis",
            "Hypothesis recorded",
            usage(start),
            analysis=analysis,
            ref=ref,
            paths=list(files),
        )
        start = time.monotonic()
        code = test_generator.generate(provider, ctx)
        ctx["test"] = code
        ctx["test_path"] = test_path
        record(
            "TEST_GENERATED",
            "Test",
            "Regression isolated",
            usage(start),
            test=code,
            test_path=test_path,
        )
        results = [verifier.run("baseline", files)]
        if not verifier.passed(results[0]):
            return record(
                "NEEDS_HUMAN_REVIEW", "Verifier", "Existing suite failed", job="", tests=results
            )
        results.append(verifier.run("regression", {**files, "test_incident.py": code}))
        if not verifier.reproduced(results[-1]):
            return record(
                "REPRODUCTION_FAILED",
                "Verifier",
                "Expected assertion not observed",
                job="",
                tests=results,
            )
        record(
            "BUG_REPRODUCED",
            "Verifier",
            "Baseline passed and regression assertion failed",
            tests=results.copy(),
        )
        for attempt in range(1, cfg.max_repair_attempts + 1):
            start = time.monotonic()
            proposal = repair.propose(provider, ctx)
            record(
                "PATCH_GENERATED",
                "Repair",
                "Minimal replacement",
                usage(start),
                attempt=attempt,
                **proposal,
            )
            record("VERIFYING", "Verifier", "Running regression, suite, Ruff and Bandit")
            candidate = {**files, **proposal["changes"]}
            isolated = candidate.copy()
            isolated["test_incident.py"] = isolated.pop(test_path)
            checks = verifier.verify(isolated)
            for r in checks:
                r["attempt"] = attempt
            results.extend(checks)
            valid = (
                len(checks) == 4
                and all(map(verifier.passed, checks))
                and verifier.count(checks[1]) >= verifier.count(results[0]) + 1
            )
            if valid and test_path != "test_incident.py":
                final_suite = verifier.run("baseline", candidate)
                final_suite.update(stage="publication_suite", attempt=attempt)
                results.append(final_suite)
                valid = (
                    verifier.passed(final_suite)
                    and verifier.count(final_suite) >= verifier.count(results[0]) + 1
                )
                if not valid:
                    ctx["publication_failure"] = final_suite
            if valid:
                record(
                    "VERIFIED",
                    "Verifier",
                    "Mandatory checks passed",
                    tests=results.copy(),
                    verified=True,
                )
                return record("AWAITING_APPROVAL", "Reporter", "Review required", job="")
            if not verifier.passed(checks[-1]):
                return record(
                    "SECURITY_CHECK_FAILED",
                    "Verifier",
                    "Bandit failed",
                    tests=results.copy(),
                    job="",
                )
            final = attempt == cfg.max_repair_attempts
            record(
                "VERIFICATION_FAILED",
                "Verifier",
                "Candidate failed",
                {"attempt": attempt, "diff": proposal["diff"]},
                tests=results.copy(),
                job="" if final else "running",
            )
            if final:
                return
            ctx["prior_failure"] = {"diff": proposal["diff"], "results": checks}
            record("RETRYING", "Repair", "Revising from verification evidence")
    except StaleDataError:
        s.rollback()
    except Exception as exc:  # noqa: BLE001 - process boundary records sanitized failures
        state = (
            "SECURITY_CHECK_FAILED"
            if isinstance(exc, PolicyError)
            else "NEEDS_HUMAN_REVIEW"
            if isinstance(exc, (IsolationError, ValueError, KeyError)) or row.data.get("approved")
            else "FAILED"
        )
        record(state, "Worker", f"{type(exc).__name__} during {row.state}", job="")
