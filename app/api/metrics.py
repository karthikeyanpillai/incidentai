from collections import Counter

from fastapi import APIRouter
from sqlalchemy import select

from app.database.store import Incident, Session
from app.orchestration.state_machine import errors

router = APIRouter()


@router.get("/metrics")
def metrics() -> dict:
    with Session() as s:
        rows = s.scalars(select(Incident)).all()
        verified = sum(bool(r.data.get("verified")) for r in rows)
        failed = sum(r.state in errors and not r.data.get("verified") for r in rows)
        durations = [r.data["updated"] - r.created for r in rows if r.state == "COMPLETED"]
        return {
            "total": len(rows),
            "active": sum(bool(r.job) for r in rows),
            "verified": verified,
            "failed": failed,
            "pull_requests": sum(bool(r.data.get("pr")) for r in rows),
            "average_seconds": sum(durations) / len(durations) if durations else None,
            "success_rate": verified / (verified + failed) if verified + failed else None,
            "states": dict(Counter(r.state for r in rows)),
        }
