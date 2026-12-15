import re

from app.security.sandbox import run


def reproduced(result: dict) -> bool:
    out = result["output"]
    return (
        result["code"] == 1
        and bool(re.search(r"(?m)^E\s+(?:assert |AssertionError)", out))
        and "FAILED test_incident.py::test_incident" in out
        and "1 failed" in out
        and "ERROR collecting" not in out
    )


def passed(result: dict) -> bool:
    return result["code"] == 0 and (
        result["stage"] in ("ruff", "bandit")
        or bool(re.search(r"\b[1-9]\d* passed", result["output"]))
    )


def count(result: dict) -> int:
    match = re.search(r"\b(\d+) passed", result["output"])
    return int(match.group(1)) if match else 0


def verify(files: dict) -> list:
    return [run(stage, files) for stage in ("regression", "suite", "ruff", "bandit")]
