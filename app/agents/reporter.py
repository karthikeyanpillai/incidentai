import re


def description(row) -> str:
    d = row.data
    a = d["analysis"]

    def plain(text):
        return re.sub(r"[^a-zA-Z0-9 .,()/_-]", " ", text)[:600]

    checks = "\n".join(
        f"- {r['stage']} · exit {r['code']} · {r['duration_s']} s" for r in d["tests"]
    )
    return f"""## Incident {row.id}
{plain(d["input"]["title"])}

### Root cause
{plain(a["hypothesis"])}

Affected component — {a["file"]} / {a["function"]}

### Proposed solution
{plain(d["explanation"])}

### Evidence
Baseline, expected failing regression, then verification in execution order.

{checks}

### Limitations
Isolated Python snapshot with preinstalled dependencies. Heuristic diagnosis. Review business behavior and run target CI before merging."""
