import hashlib
import json
import time
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database.store import Incident, Receipt, Session
from app.orchestration.state_machine import move
from app.schemas import Input


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def submit(payload: Input, key: str = "") -> Incident:
    data = payload.model_dump()
    fp = digest(json.dumps(data, sort_keys=True))
    for _ in range(3):
        with Session() as s:
            if key and (seen := s.get(Receipt, digest(key))):
                row = s.get(Incident, seen.incident)
                if row.fingerprint != fp:
                    raise HTTPException(409, "Key reused")
                return row
            row = s.scalar(select(Incident).where(Incident.fingerprint == fp))
            fresh = row is None
            if fresh:
                row = Incident(
                    id=uuid.uuid4().hex,
                    fingerprint=fp,
                    created=time.time(),
                    job="queued",
                    data={"input": data, "attempt": 0},
                )
                s.add(row)
            if key:
                s.add(Receipt(key=digest(key), incident=row.id))
            try:
                if fresh:
                    move(s, row, "RECEIVED", "Intake", "Queued", {"provider": payload.provider})
                else:
                    s.commit()
                return row
            except IntegrityError:
                s.rollback()
    raise HTTPException(409, "Concurrent submission")


def severity(data: dict) -> str:
    if data["severity"] != "auto":
        return data["severity"]
    text = str(data).lower()
    return (
        "critical" if "outage" in text else "high" if "500" in text or "crash" in text else "medium"
    )
