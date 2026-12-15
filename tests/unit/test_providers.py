import json
import subprocess
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.providers.codex import CodexProvider
from app.providers.local import LocalModelProvider
from app.schemas import Patch
from app.security.sandbox import IsolationError, run


def test_contract(monkeypatch):
    value = Patch(old="a", new="b", explanation="example")

    def fake(cmd, **kwargs):
        assert "read-only" in cmd and "--disable" in cmd
        assert "GITHUB_TOKEN" not in kwargs["env"]
        root = Path(kwargs["cwd"])
        assert not json.loads((root / "schema.json").read_text())["additionalProperties"]
        (root / "answer.json").write_text(value.model_dump_json())
        return subprocess.CompletedProcess(
            cmd, 0, stdout=b'{"type":"turn.completed","usage":{"input_tokens":17}}'
        )

    monkeypatch.setattr(subprocess, "run", fake)
    provider = CodexProvider()
    assert provider.generate(Patch, {}) == value and provider.usage["input_tokens"] == 17


def test_local(monkeypatch):
    def reply(url, **kwargs):
        return httpx.Response(200, json={"response": "summary"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", reply)
    assert LocalModelProvider().summarize({}) == "summary"


def test_config():
    with pytest.raises(ValueError):
        Settings(require_human_approval=False)
    with pytest.raises(ValueError):
        Settings(ollama_base_url="http://example.com")
    with pytest.raises(ValueError):
        Settings(dry_run=False, github_token="")


def test_no_host_execution(monkeypatch):
    def unavailable(args, **kwargs):
        assert args[0] == "docker" and "--network=none" in args and "--read-only" in args
        assert not any("docker.sock" in arg for arg in args)
        raise FileNotFoundError()

    monkeypatch.setattr(subprocess, "Popen", unavailable)
    with pytest.raises(IsolationError):
        run("suite", {})
