"""Replay the reviewed Codex proposal only in the isolated runner."""
import os
from pathlib import Path

import pytest

from app.agents.verifier import count, passed, reproduced, run, verify


@pytest.mark.skipif(os.getenv("RUN_DOCKER") != "1", reason="Requires runner image")
def test_cart_rounding():
    root = Path("demo/checkout")
    files = {p.name: p.read_text(encoding="utf8") for p in root.glob("*.py")}
    files["tests/test_pricing.py"] = files.pop("test_pricing.py")
    baseline = run("baseline", files)
    assert passed(baseline) and count(baseline) == 1, baseline
    files["test_incident.py"] = (root / "regression.txt").read_text(encoding="utf8")
    failure = run("regression", files)
    assert reproduced(failure), failure
    assert "336" in failure["output"] and "337" in failure["output"], failure
    original = "discount(unit) * quantity"
    assert files["pricing.py"].count(original) == 1
    files["pricing.py"] = files["pricing.py"].replace(original, "discount(subtotal)")
    results = verify(files)
    assert all(passed(result) for result in results), results
    assert count(results[1]) == 3, results
