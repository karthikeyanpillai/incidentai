import re


def clean(value: str) -> str:
    value = re.sub(
        r"(?i)(?:bearer\s+|(?:password|token|secret|api[_-]?key|authorization|cookie)[\"']?\s*[:=]\s*)[^\r\n]+",
        "[REDACTED]",
        value,
    )
    return re.sub(
        r"(?i)(?:gh[pousr]_|github_pat_|sk-|AKIA)[\w-]{8,}|[\w.+-]+@[\w.-]+\.\w+|://[^/\s]+@|-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*",
        "[REDACTED]",
        value,
    ).replace("\r\n", "\n")
