from fastapi.testclient import TestClient

from app.agents.intake import submit
from app.main import app
from app.schemas import Input


def test_health():
    c = TestClient(app)
    for path in ["/ready", "/health", "/docs", "/openapi.json"]:
        assert c.get(path).status_code == 200
    row = submit(Input(logs="token=private"))
    assert row.id == submit(Input(logs="token=private")).id
    assert "private" not in str(row.data)
