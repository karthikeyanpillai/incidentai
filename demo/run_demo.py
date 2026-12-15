"""Submit one or all built-in examples to the running API."""

import argparse
import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(".env")
parser = argparse.ArgumentParser()
parser.add_argument("--provider", choices=["codex", "mock"], default="mock")
parser.add_argument(
    "--case", choices=["discount", "profile", "divide", "page", "average", "all"], default="all"
)
args = parser.parse_args()
for path in sorted(Path("demo/sample_incidents").glob("*.json")):
    if args.case not in ("all", path.stem):
        continue
    payload = json.loads(path.read_text())
    r = httpx.post(
        "http://127.0.0.1:" + os.getenv("APP_PORT", "8000") + "/api/v1/incidents",
        json=dict(payload, provider=args.provider),
        headers={"X-API-Key": os.environ["APP_API_KEY"]},
    )
    r.raise_for_status()
    print(path.stem, r.json()["id"], r.json()["state"])
