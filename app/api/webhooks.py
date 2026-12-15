import hmac
import json

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.agents.intake import submit
from app.config import cfg
from app.schemas import Input

router = APIRouter()


@router.post("/webhooks/github", status_code=202)
async def webhook(request: Request) -> dict:
    secret = cfg.github_webhook_secret.get_secret_value()
    body = await request.body()
    delivery = request.headers.get("x-github-delivery")
    sig = "sha256=" + hmac.digest(secret.encode(), body, "sha256").hex()
    if (
        not secret
        or not delivery
        or not hmac.compare_digest(
            sig.encode(), request.headers.get("x-hub-signature-256", "").encode()
        )
    ):
        raise HTTPException(401, "Invalid signature")
    try:
        event = json.loads(body)
        if request.headers.get("x-github-event") != "issues" or event["action"] != "opened":
            return {"ignored": True}
        if event["repository"]["full_name"] != cfg.github_repo:
            raise HTTPException(403, "Wrong repository")
        item = event["issue"]
        payload = Input(
            repository="https://github.com/" + cfg.github_repo,
            title=item["title"],
            issue=item["number"],
            provider="codex",
        )
    except (TypeError, ValueError, KeyError) as exc:
        raise HTTPException(422, "Invalid event") from exc
    row = await run_in_threadpool(submit, payload, "github:" + delivery)
    return {"id": row.id}
