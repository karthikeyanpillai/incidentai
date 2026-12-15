import pytest

from app.agents.repository import eligible
from app.agents.verifier import reproduced
from app.security.policies import PolicyError, safe


@pytest.mark.parametrize(
    "name",
    ["../lib.py", "auth.py", ".env", ".github/workflows/x.yml", "policies.py", "C:/tmp/file.py"],
)
def test_paths(name):
    assert not eligible(name)


def test_policy():
    with pytest.raises(PolicyError):
        safe("import os")
    assert not reproduced({"code": 1, "output": "ImportError"})
