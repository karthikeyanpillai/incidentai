import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.skipif(os.getenv("CHECK_UI") != "1", reason="Needs seeded running local API")
def test_dashboard(monkeypatch):
    from dotenv import dotenv_values

    monkeypatch.setenv("APP_API_KEY", dotenv_values(".env")["APP_API_KEY"])
    view = AppTest.from_file(str(Path("dashboard/app.py").resolve()), default_timeout=30).run()
    assert not view.exception and not view.error
    assert len(view.metric) == 7
    assert view.radio and view.tabs and view.code
    view.radio[0].set_value(view.radio[0].value).run()
    assert not view.exception


def test_pipeline_and_diff(monkeypatch):
    """Exercise both views with the recorded discount API response."""
    import json

    import httpx

    row = json.loads(Path("docs/evidence/codex-discount.json").read_text(encoding="utf8"))
    summary = {"id": row["id"], "title": "Discount", "provider": "codex"}
    metrics = {
        "total": 1,
        "active": 0,
        "verified": 1,
        "failed": 0,
        "pull_requests": 0,
        "average_seconds": None,
        "success_rate": 100,
        "states": {row["state"]: 1},
    }

    def request(method, url, **kwargs):
        assert method == "GET"
        value = metrics if url.endswith("metrics") else [summary] if "limit=" in url else row
        return httpx.Response(200, json=value)

    monkeypatch.setattr(httpx, "request", request)
    view = AppTest.from_file(str(Path("dashboard/app.py").resolve()), default_timeout=20).run()
    assert not view.exception and not view.error
    view.segmented_control[0].set_value("Reproduce").run()
    assert any("2 of " in c.value for c in view.caption)
    view.segmented_control[1].set_value("Unified diff").run()
    assert not view.exception
    assert any(row["data"]["diff"].strip() in c.value for c in view.code)
