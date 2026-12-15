import json
import logging
import time

from sqlalchemy import select
from sqlalchemy.orm.exc import StaleDataError

from app.config import cfg
from app.database.store import Incident, Session
from app.orchestration.state_machine import move
from app.orchestration.workflow import process


def once() -> bool:
    with Session() as s:
        row = s.scalar(
            select(Incident)
            .where(
                Incident.job.in_(["queued", "publish"])
                | ((Incident.job == "running") & (Incident.lease < time.time()))
            )
            .order_by(Incident.created)
        )
        if row is None:
            return False
        try:
            if row.job == "running":
                move(
                    s,
                    row,
                    "NEEDS_HUMAN_REVIEW",
                    "Worker",
                    "Lease expired. Inspect prior effects before retry.",
                    job="",
                )
                return True
            row.job = "running"
            row.lease = time.time() + cfg.execution_timeout_seconds * 8 + 600
            s.commit()
            process(s, row)
        except StaleDataError:
            s.rollback()
        return True


def main():
    logging.basicConfig(level=cfg.log_level, format="%(message)s")
    while True:
        try:
            if not once():
                time.sleep(1)
        except Exception as exc:  # noqa: BLE001 - process boundary records sanitized failures
            logging.getLogger(__name__).error(json.dumps({"worker_error": type(exc).__name__}))
            time.sleep(3)


if __name__ == "__main__":
    main()
