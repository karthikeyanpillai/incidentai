import json
from pathlib import Path

import pytest

from app.agents.intake import submit
from app.agents.repository import demo_files, inspect
from app.agents.root_cause import analyze
from app.database.store import Incident, Session
from app.orchestration.state_machine import move
from app.providers.mock import MockProvider
from app.schemas import Input


@pytest.mark.parametrize("file", list(Path("demo/sample_incidents").glob("*.json")))
def test_cases(file):
    ctx = inspect(demo_files(), json.loads(file.read_text()))
    assert analyze(MockProvider(), ctx).file == "service.py"


def test_state():
    row = submit(Input(logs="crash"))
    with Session() as s:
        obj = s.get(Incident, row.id)
        with pytest.raises(ValueError):
            move(s, obj, "VERIFIED", "Bad", "skip")
        move(s, obj, "VALIDATED", "Intake", "ok")
        assert len(obj.timeline) == 2
