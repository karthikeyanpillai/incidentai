from fastapi import APIRouter, Header, HTTPException, Query
from sqlalchemy import select

from app.agents.intake import submit
from app.config import cfg
from app.database.store import Incident, Session
from app.orchestration.state_machine import errors, move
from app.schemas import Detail, Input

router = APIRouter(prefix="/incidents")


def get(s, id):
    row = s.get(Incident, id)
    if not row:
        raise HTTPException(404, "Unknown incident")
    return row


@router.post("", status_code=202)
def create(payload: Input | str, idempotency_key: str = Header("", max_length=180)) -> Detail:
    if isinstance(payload, str):
        if not payload.strip():
            raise HTTPException(422, "Empty incident")
        payload = Input(logs=payload)
    return submit(payload, "api:" + idempotency_key if idempotency_key else "")


@router.get("")
def listing(offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)) -> list[dict]:
    with Session() as s:
        return [
            {
                "id": r.id,
                "state": r.state,
                "title": r.data["input"]["title"],
                "provider": r.data["input"]["provider"],
                "created": r.created,
            }
            for r in s.scalars(
                select(Incident).order_by(Incident.created.desc()).offset(offset).limit(limit)
            )
        ]


@router.get("/{id}")
def detail(id: str) -> Detail:
    with Session() as s:
        return get(s, id)


@router.get("/{id}/timeline")
def timeline(id: str) -> list[dict]:
    return detail(id).timeline


@router.get("/{id}/analysis")
def analysis(id: str) -> dict:
    return detail(id).data.get("analysis", {})


@router.get("/{id}/tests")
def tests(id: str) -> list[dict]:
    return detail(id).data.get("tests", [])


@router.get("/{id}/diff")
def diff(id: str) -> dict:
    return {"diff": detail(id).data.get("diff", "")}


@router.post("/{id}/cancel")
def cancel(id: str) -> Detail:
    with Session() as s:
        r = get(s, id)
        if r.state in {"CANCELLED", "COMPLETED", "PR_CREATED"} or r.data.get("approved"):
            raise HTTPException(409, "Cannot cancel")
        move(s, r, "CANCELLED", "Reviewer", "Cancelled or rejected", job="")
        return r


@router.post("/{id}/retry")
def retry(id: str) -> Detail:
    with Session() as s:
        r = get(s, id)
        if r.state not in errors or r.job or r.data.get("approved"):
            raise HTTPException(409, "Cannot retry")
        r.data = {
            "input": r.data["input"],
            "attempt": 0,
            "updated": r.data["updated"],
            "history": [
                *r.data.get("history", []),
                {k: v for k, v in r.data.items() if k != "history"},
            ],
        }
        move(s, r, "RECEIVED", "Reviewer", "Manual restart", job="queued")
        return r


@router.post("/{id}/approve")
def approve(id: str) -> Detail:
    with Session() as s:
        r = get(s, id)
        if r.state != "AWAITING_APPROVAL" or r.job or not r.data.get("verified"):
            raise HTTPException(409, "No verified candidate")
        if r.data["input"]["dry_run"]:
            move(
                s, r, "COMPLETED", "Reviewer", "Approved dry run. No remote writes.", approved=True
            )
        else:
            if cfg.dry_run:
                raise HTTPException(409, "Publication disabled")
            move(
                s,
                r,
                "AWAITING_APPROVAL",
                "Reviewer",
                "Approved for draft publication",
                approved=True,
                job="publish",
            )
        return r
