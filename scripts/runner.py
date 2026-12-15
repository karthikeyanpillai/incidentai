"""Only installed in the disposable test image. Receive filtered text over stdin."""

import json
import os
import sys
from pathlib import Path

commands = {
    "baseline": ["python", "-B", "-m", "pytest", "-q", "tests", "-p", "no:cacheprovider"],
    "regression": [
        "python",
        "-B",
        "-m",
        "pytest",
        "-q",
        "test_incident.py",
        "-p",
        "no:cacheprovider",
    ],
    "suite": [
        "python",
        "-B",
        "-m",
        "pytest",
        "-q",
        "tests",
        "test_incident.py",
        "-p",
        "no:cacheprovider",
    ],
    "ruff": ["ruff", "check", "--isolated", "--no-cache", "."],
    "bandit": ["bandit", "-q", "-r", ".", "-x", "./tests,./test_incident.py"],
}
os.chdir(os.environ["WORKSPACE"])
for name, body in json.load(sys.stdin).items():
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not name.endswith(".py"):
        raise ValueError("Invalid file")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf8")
args = commands[sys.argv[1]]
os.execvp(args[0], args)
