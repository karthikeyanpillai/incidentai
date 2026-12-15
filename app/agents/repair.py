import ast
import difflib
import subprocess
import tempfile

from app.agents.repository import eligible
from app.config import cfg
from app.schemas import Patch
from app.security.policies import enforce, safe


def propose(provider, context):
    """Constrain one replacement to the identified function, preserving surrounding AST."""
    patch = provider.generate(Patch, context)
    info = context["analysis"]
    path = info["file"]
    enforce(eligible(path) and "test" not in path.lower())
    safe(info["function"])
    source = context["files"][path]
    safe(patch.new)
    safe(patch.old)
    enforce(patch.old != patch.new and source.count(patch.old) == 1)
    changed = source.replace(patch.old, patch.new)

    def frame(text, needle):
        tree = ast.parse(text)
        functions = [
            n
            for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == info["function"]
        ]
        enforce(len(functions) == 1)
        fn = functions[0]
        body = "".join(text.splitlines(keepends=True)[fn.body[0].lineno - 1 : fn.end_lineno])
        enforce(needle in body)
        safe(body.strip())
        enforce(
            not any(
                isinstance(n, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal))
                for n in ast.walk(fn)
            )
        )
        fn.body = []
        return ast.dump(tree)

    enforce(frame(source, patch.old) == frame(changed, patch.new))
    test_path = context.get("test_path", "test_incident.py")
    enforce(test_path in {"test_incident.py", "tests/test_pagination.py"})
    enforce(test_path.lower() not in {p.lower() for p in context["files"]})
    files = {path: changed, test_path: context["test"]}
    diff = ""
    for name, new in files.items():
        old = context["files"].get(name, "")
        enforce(new.endswith("\n") and not new.startswith("\ufeff"))
        diff += "".join(
            difflib.unified_diff(
                old.splitlines(True),
                new.splitlines(True),
                "a/" + name if old else "/dev/null",
                "b/" + name,
            )
        )
    enforce(sum(line.startswith(("+", "-")) for line in diff.splitlines()) <= cfg.max_patch_lines)
    with tempfile.TemporaryDirectory() as d:
        check = subprocess.run(
            ["git", "apply", "--numstat", "-"],
            cwd=d,
            input=diff.encode(),
            capture_output=True,
            timeout=10,
            check=True,
        )
        enforce(len(check.stdout.splitlines()) == 2)
    return {
        "diff": diff,
        "changes": files,
        "explanation": patch.explanation,
        "before": patch.old,
        "after": patch.new,
    }
