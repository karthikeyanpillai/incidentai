"""Fixed commands, ephemeral tmpfs, no bind mounts or forwarded environment."""

import json
import subprocess
import threading
import time
import uuid

from app.config import cfg
from app.security.redaction import clean


class IsolationError(Exception):
    pass


def run(stage: str, files: dict) -> dict:
    started = time.monotonic()
    name = "incidentai-" + uuid.uuid4().hex
    args = [
        "docker",
        "run",
        "--pull=never",
        "--name",
        name,
        "--rm",
        "-i",
        "--network=none",
        "--read-only",
        "--user=65534:65534",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--cpus=1",
        "--memory=512m",
        "--memory-swap=512m",
        "--pids-limit=64",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=64m,mode=1777",
        "--log-driver=none",
        "incidentai-runner:1",
        stage,
    ]
    payload = json.dumps({k: v for k, v in files.items() if k.endswith(".py")}).encode()
    output = bytearray()

    def exchange():
        try:
            proc.stdin.write(payload)
            proc.stdin.close()
            while block := proc.stdout.read(4096):
                if len(output) < 65536:
                    output.extend(block)
        except OSError:
            return

    try:
        with subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        ) as proc:
            thread = threading.Thread(target=exchange, daemon=True)
            thread.start()
            try:
                code = proc.wait(timeout=cfg.execution_timeout_seconds)
            except subprocess.TimeoutExpired:
                proc.kill()
                subprocess.run(
                    ["docker", "rm", "-f", name], capture_output=True, timeout=10, check=False
                )
                raise
            thread.join(3)
            if thread.is_alive() or code >= 125 or code < 0 or len(output) >= 65536:
                raise IsolationError()
    except (OSError, subprocess.SubprocessError) as exc:
        raise IsolationError() from exc
    text = output.decode(errors="replace")
    return {
        "stage": stage,
        "code": code,
        "output": clean(text[-4000:]),
        "duration_s": round(time.monotonic() - started, 3),
    }
