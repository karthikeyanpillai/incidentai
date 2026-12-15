import ast

from app.schemas import Regression
from app.security.policies import enforce, safe


def generate(provider, context):
    code = provider.generate(Regression, context).code.strip() + "\n"
    safe(code)
    nodes = ast.parse(code).body
    allowed = {p.split("/")[0].split(".")[0] for p in context["files"]} | {"fastapi"}
    for node in nodes[:-1]:
        enforce(isinstance(node, ast.ImportFrom) and node.module.split(".")[0] in allowed)
    enforce(bool(nodes))
    fn = nodes[-1]
    enforce(
        all(
            isinstance(t, ast.Name)
            for node in ast.walk(fn)
            if isinstance(node, ast.Assign)
            for t in node.targets
        )
    )
    enforce(
        not any(
            isinstance(n, (ast.Lambda, ast.NamedExpr, ast.Yield, ast.YieldFrom))
            for n in ast.walk(fn)
        )
    )
    enforce(
        isinstance(fn, ast.FunctionDef)
        and fn.name == "test_incident"
        and not fn.decorator_list
        and not fn.args.args
        and not fn.args.kwonlyargs
        and not fn.args.posonlyargs
        and not fn.args.vararg
        and not fn.args.kwarg
        and not fn.returns
    )
    enforce(all(isinstance(n, (ast.Assign, ast.Assert)) for n in fn.body[:-1]))
    enforce(
        isinstance(fn.body[-1], ast.Assert)
        and isinstance(fn.body[-1].test, (ast.Compare, ast.BoolOp))
    )
    enforce(any(isinstance(n, ast.Call) for n in ast.walk(fn)))
    return code
