import itertools
import json
import logging
import time
from datetime import UTC, datetime

from app.config import cfg

chain = [
    "RECEIVED",
    "VALIDATED",
    "TRIAGED",
    "ANALYZING",
    "ROOT_CAUSE_IDENTIFIED",
    "TEST_GENERATED",
    "BUG_REPRODUCED",
    "PATCH_GENERATED",
    "VERIFYING",
    "VERIFIED",
    "AWAITING_APPROVAL",
    "PR_CREATED",
    "COMPLETED",
]
errors = {
    "FAILED",
    "REPRODUCTION_FAILED",
    "SECURITY_CHECK_FAILED",
    "NEEDS_HUMAN_REVIEW",
    "VERIFICATION_FAILED",
}
edges = {a: {b} for a, b in itertools.pairwise(chain)}
edges.update(
    RETRYING={"PATCH_GENERATED"},
    VERIFICATION_FAILED={"RETRYING"},
    AWAITING_APPROVAL={"PR_CREATED", "COMPLETED", "AWAITING_APPROVAL"},
)
for state in errors:
    edges.setdefault(state, set()).add("RECEIVED")


def move(s, row, state: str, agent: str, message: str, evidence=None, job=None, **updates):
    """Commit one optimistic transition including its structured evidence."""
    old = row.state
    if (
        old
        and state not in edges.get(old, set())
        and not (state in errors | {"CANCELLED"} and old not in {"COMPLETED", "CANCELLED"})
    ):
        raise ValueError("Illegal transition")
    now = time.time()
    event = {
        "incident_id": row.id,
        "previous": old,
        "state": state,
        "timestamp": datetime.now(UTC).isoformat(),
        "agent": agent,
        "duration_s": round(now - row.data.get("updated", row.created), 3),
        "message": message,
        "evidence": evidence or {},
        "error": message if state in errors else None,
    }
    row.timeline = [*(row.timeline or []), event]
    row.state = state
    row.data = {**row.data, **updates, "updated": now}
    if job is not None:
        row.job = job
    if row.job == "running":
        row.lease = now + cfg.execution_timeout_seconds * 8 + 600
    s.commit()
    logging.getLogger(__name__).info(
        json.dumps({k: v for k, v in event.items() if k != "evidence"})
    )
