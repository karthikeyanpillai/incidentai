import json
import logging
import secrets
import uuid

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException as StarletteError

from app.config import cfg
from app.database.store import Incident, Session

logging.basicConfig(level=cfg.log_level, format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
app = FastAPI(title=cfg.app_name, version="1.0")


def auth(x_api_key: str = Header("")):
    if not secrets.compare_digest(x_api_key.encode(), cfg.app_api_key.get_secret_value().encode()):
        raise HTTPException(401, "Unauthorized")


def error(status, message):
    return JSONResponse({"error": message}, status_code=status)


@app.exception_handler(StarletteError)
async def http_error(request, exc):
    return error(exc.status_code, exc.detail)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return error(422, "Invalid request or disallowed repository")


@app.middleware("http")
async def guard(request: Request, call_next):
    cid = uuid.uuid4().hex
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > cfg.max_request_bytes:
            response = error(413, "Payload too large")
            break
        body.extend(chunk)
    else:
        request._body = bytes(body)
        try:
            response = await call_next(request)
        except StaleDataError:
            response = error(409, "State changed")
        except Exception as exc:  # noqa: BLE001 - process boundary records sanitized failures
            logging.getLogger(__name__).error(
                json.dumps({"request_id": cid, "error": type(exc).__name__})
            )
            response = error(500, "Internal error")
    response.headers["X-Request-ID"] = cid
    logging.getLogger(__name__).info(
        json.dumps({"request_id": cid, "status": response.status_code})
    )
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict:
    try:
        with Session() as s:
            s.execute(select(Incident.id).limit(1))
    except Exception as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"database": "ready"}


def register():
    from fastapi import Depends

    from app.api import incidents, metrics, webhooks

    for router in [incidents.router, metrics.router]:
        app.include_router(router, prefix="/api/v1", dependencies=[Depends(auth)])
    app.include_router(webhooks.router, prefix="/api/v1")


register()
