import ast
import re
from pathlib import Path

from app.security.redaction import clean


def eligible(path: str) -> bool:
    return bool(
        re.fullmatch(r"(?:[A-Za-z_]\w*/)*[A-Za-z_]\w*\.py", path, re.ASCII)
    ) and not re.search(
        "auth|secret|secur|policy|policies|approval|deploy|config|credential|password|token|permission|venv|vendor|migration|setup|pytest|conftest|sitecustomize|usercustomize",
        path,
        re.IGNORECASE,
    )


def demo_files():
    base = Path("demo/buggy_app")
    return {
        p.relative_to(base).as_posix(): p.read_text(encoding="utf8")
        for p in base.rglob("*.py")
        if not p.is_symlink()
    }


def inspect(files: dict, incident: dict) -> dict:
    if len({name.lower() for name in files}) != len(files):
        raise ValueError("Ambiguous files")
    if not files or len(files) > 60 or sum(map(len, files.values())) > 100000:
        raise ValueError("Oversize repository")
    symbols = {}
    for path, text in files.items():
        if len(text) > 30000 or clean(text) != text or "[REDACTED]" in text:
            raise ValueError("Sensitive or large file")
        if path in ("requirements.txt", "pyproject.toml"):
            continue
        if not eligible(path) or path.lower() == "test_incident.py":
            raise ValueError("Unsupported path")
        if path.rsplit("/", 1)[-1].startswith("test_") and not path.startswith("tests/"):
            raise ValueError("Unsupported test layout")
        if "test" not in path.lower():
            symbols[path] = [
                n.name
                for n in ast.walk(ast.parse(text))
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            ]
    return {"incident": incident, "files": files, "symbols": symbols}
