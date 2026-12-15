import re

from app.security.redaction import clean


class PolicyError(ValueError):
    pass


def enforce(condition):
    if not condition:
        raise PolicyError("Change outside allowed scope")


def safe(text: str):
    enforce(0 < len(text) < 8000 and clean(text) == text)
    enforce(
        not re.search(
            r"(?i)(?:__|#|;|\\$|\b(?:os|sys|eval|exec|compile|open|globals|locals|getattr|setattr|subprocess|socket|requests|shutil|skip|xfail|pytest|monkeypatch|auth\w*|secur\w*|permission\w*|password|token|secret|verify|policy|credentials|admin|exit|quit|importlib|builtins)\b)",
            text,
            re.MULTILINE,
        )
    )
