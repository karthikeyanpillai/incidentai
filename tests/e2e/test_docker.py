import json
import os
from pathlib import Path

import pytest

from app.agents.repair import propose
from app.agents.repository import demo_files, inspect
from app.agents.root_cause import analyze
from app.agents.test_generator import generate
from app.agents.verifier import passed, reproduced, run, verify
from app.providers.codex import CodexProvider
from app.providers.mock import MockProvider


@pytest.mark.skipif(os.getenv("RUN_DOCKER") != "1", reason="Requires runner image")
@pytest.mark.parametrize(
    "sample", sorted(Path("demo/sample_incidents").glob("*.json")), ids=lambda p: p.stem
)
def test_real_execution(sample):
    provider = CodexProvider() if os.getenv("RUN_CODEX") == "1" else MockProvider()
    ctx = inspect(demo_files(), json.loads(sample.read_text()))
    ctx["analysis"] = analyze(provider, ctx).model_dump()
    ctx["test"] = generate(provider, ctx)
    red = run("regression", {**ctx["files"], "test_incident.py": ctx["test"]})
    assert reproduced(red), red
    changes = propose(provider, ctx)
    results = verify({**ctx["files"], **changes["changes"]})
    print(
        sample.stem,
        type(provider).__name__,
        red["code"],
        [(r["stage"], r["code"]) for r in results],
    )
    assert all(map(passed, results)), results
