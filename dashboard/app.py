"""Local operator console. Only the server holds the API key."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

st.set_page_config(
    page_title="IncidentAI · Operations", page_icon=":material/monitor_heart:", layout="wide"
)
load_dotenv(".env")
base = os.getenv("API_URL", "http://127.0.0.1:" + os.getenv("APP_PORT", "8000")) + "/api/v1/"


def api(path: str, payload=None):
    try:
        r = httpx.request(
            "GET" if payload is None else "POST",
            base + path,
            json=payload,
            headers={"X-API-Key": os.environ["APP_API_KEY"]},
            timeout=8,
            trust_env=False,
        )
        if r.is_error:
            st.error(f"API {r.status_code} · " + r.json()["error"])
            st.stop()
        return r.json()
    except (httpx.HTTPError, KeyError, ValueError):
        st.error("API unavailable. Check the server address and operator key.")
        st.stop()


@st.dialog("Report an incident", width="large")
def submit():
    samples = {
        p.stem: json.loads(p.read_text())
        for p in sorted(Path("demo/sample_incidents").glob("*.json"))
    }
    selected = st.selectbox("Starting point", ["Custom", *samples])
    sample = samples.get(selected, {})
    with st.form("report" + selected):
        repo = st.text_input("Repository URL or demo", "demo")
        title = st.text_input("Issue title", sample.get("title", ""))
        description = st.text_area("Expected and observed behavior", sample.get("description", ""))
        trace = st.text_area("Stack trace", sample.get("stack_trace", ""))
        logs = st.text_area("Error logs")
        a, b = st.columns(2)
        severity = a.selectbox("Severity", ["auto", "low", "medium", "high", "critical"])
        provider = b.selectbox("Repair provider", ["codex", "mock"], index=1 if sample else 0)
        dry = st.checkbox("Dry run · keep changes local", True)
        st.caption(
            "Codex receives filtered source and incident data. Mock supports the five built-in examples."
        )
        if st.form_submit_button("Queue incident", type="primary"):
            item = api(
                "incidents",
                {
                    "repository": repo,
                    "title": title,
                    "description": description,
                    "stack_trace": trace,
                    "logs": logs,
                    "severity": severity,
                    "provider": provider,
                    "dry_run": dry,
                },
            )
            st.session_state.focus = item["id"]
            st.session_state.page = 1
            st.rerun()


with st.sidebar:
    st.header("IncidentAI", anchor=False)
    st.caption("Detect. Diagnose. Repair. Verify.")
    if st.button("New incident", type="primary", icon=":material/add:", width="stretch"):
        submit()
    st.divider()
    st.caption("WORKSPACE")
    st.write("Local operator")
    st.caption("Review each verified diff before approving. Remote publication creates a draft PR.")
    refresh = st.toggle("Refresh every 5 seconds", True)
    if st.button("Refresh now", icon=":material/refresh:"):
        st.rerun()


def checks(results):
    for index, result in enumerate(results):
        expected = index == 1 and result["code"] == 1
        label = "Failure observed" if expected else "Passed" if result["code"] == 0 else "Failed"
        with st.expander(
            f"{index + 1:02}  ·  {result['stage'].title()}  /  {label}  /  {result['duration_s']} s"
        ):
            st.code(result["output"] or f"Exit code {result['code']}", language="text")


def action(path, verb, label, primary=False):
    if st.button(label, type="primary" if primary else "secondary", key=path + verb):
        api(path + "/" + verb, {})
        st.rerun()


@st.fragment(run_every=5 if refresh else None)
def console():
    m = api("metrics")
    st.subheader("Repair overview", anchor=False)
    st.caption(
        "IncidentAI   /   All incidents · Outcomes reflect saved runs, including simulations."
    )
    with st.container(horizontal=True):
        for key, label in [
            ("total", "Incidents"),
            ("active", "Active"),
            ("verified", "Verified"),
            ("failed", "Failed"),
            ("pull_requests", "Draft PRs"),
            ("average_seconds", "Avg. completion"),
            ("success_rate", "Success rate"),
        ]:
            v = m[key]
            display = (
                "—"
                if v is None
                else f"{v:.0%}"
                if key == "success_rate"
                else f"{v / 60:.1f}m"
                if v >= 60
                else f"{v:.1f}s"
                if key == "average_seconds"
                else str(v)
            )
            st.metric(label, display, border=True, width=155)
    if not m["total"]:
        st.info(
            "Queue an incident to begin. Choose a built-in example for a credential-free mock repair."
        )
        return
    left, right = st.columns([1, 2.7], gap="large")
    with left:
        st.markdown("#### Incident queue")
        states = m["states"]
        fig = go.Figure(
            go.Bar(
                x=list(states.values()),
                y=[k.replace("_", " ").title() for k in states],
                orientation="h",
                marker_color=[
                    "#087D72" if k == "COMPLETED" else "#AD4B25" if "FAIL" in k else "#4865B0"
                    for k in states
                ],
                text=list(states.values()),
                textposition="inside",
                hovertemplate="%{y} · %{x} incidents<extra></extra>",
            )
        )
        fig.update_layout(
            height=60 + 30 * len(states),
            margin={"t": 4, "b": 4, "l": 0, "r": 0},
            xaxis_visible=False,
            showlegend=False,
        )
        st.plotly_chart(fig, config={"displayModeBar": False})
        page = st.number_input("Page", 1, max(1, (m["total"] + 9) // 10), key="page")
        items = api(f"incidents?limit=10&offset={(page - 1) * 10}")
        labels = {r["id"]: r["title"] + " · " + r["provider"] + " / " + r["id"][:5] for r in items}
        if not labels:
            return
        if st.session_state.get("focus") not in labels:
            st.session_state.focus = next(iter(labels))
        selected = st.radio("Select an incident", list(labels), format_func=labels.get, key="focus")
    with right:
        path = "incidents/" + selected
        row = api(path)
        d = row["data"]
        inp = d["input"]
        state = row["state"]
        with st.container(border=True):
            with st.container(horizontal=True):
                st.badge(state.replace("_", " "), color="green" if d.get("verified") else "orange")
                st.badge(
                    "Codex CLI" if inp["provider"] == "codex" else "Mock demonstration",
                    color="blue",
                )
                st.badge("Local dry run" if inp["dry_run"] else "Live publication", color="gray")
            st.text(inp["title"])
            st.caption(
                f"{selected}  ·  {d.get('severity', inp['severity'])} severity  ·  Attempt {d['attempt']}"
            )
            st.text(inp["description"])
            if sync := d.get("github_sync"):
                st.link_button(f"Open GitHub PR #{sync['number']}", d["pr"])
                st.caption(f"{sync['repo']} · {sync['base'][:8]} → {sync['head'][:8]}")
                if sync["status"] == "linked":
                    st.info("Published separately. Direct GitHub REST verification pending.")
                else:
                    st.caption(f"REST readback · Open draft, unmerged at {sync['checked_at']}")
                    if sync["status"] == "replayed":
                        st.success("Remote files matched and Docker verification passed.")
                        with st.expander("View replay results"):
                            checks(sync["checks"])
                    else:
                        st.warning("Remote files matched. Docker replay incomplete.")
            elif d.get("pr"):
                st.link_button("Open draft PR", d["pr"])
            if row["timeline"][-1]["error"]:
                st.warning(row["timeline"][-1]["error"])
        timeline, analysis, patch, tests, report = st.tabs(
            ["Timeline", "Diagnosis", "Changes", "Checks", "Report"]
        )
        with timeline:
            events = row["timeline"]
            st.markdown("#### Repair pipeline")
            stages = {
                "Intake": {"RECEIVED", "VALIDATED", "TRIAGED"},
                "Diagnosis": {"ANALYZING", "ROOT_CAUSE_IDENTIFIED"},
                "Reproduce": {"TEST_GENERATED", "BUG_REPRODUCED", "REPRODUCTION_FAILED"},
                "Patch": {"PATCH_GENERATED", "RETRYING"},
                "Verify": {"VERIFYING", "VERIFIED", "VERIFICATION_FAILED", "SECURITY_CHECK_FAILED"},
                "Review": {"AWAITING_APPROVAL", "PR_CREATED", "COMPLETED"},
            }
            seen = {e["state"] for e in events}
            options = ["All"] + [k for k, v in stages.items() if seen & v]
            stage = (
                st.segmented_control(
                    "Filter recorded events",
                    options,
                    default="All",
                    key="stage_" + selected,
                    label_visibility="collapsed",
                )
                or "All"
            )
            filtered = [e for e in events if stage == "All" or e["state"] in stages[stage]]
            st.caption(f"{len(filtered)} of {len(events)} events · Latest first · UTC")
            for event in reversed(filtered):
                stamp = datetime.fromisoformat(event["timestamp"]).astimezone(UTC)
                with st.expander(
                    f"{stamp:%H:%M:%S} UTC  ·  {event['state'].replace('_', ' ').title()}  ·  {event['duration_s']} s"
                ):
                    st.text(event["agent"] + " / " + event["message"])
                    if event["evidence"]:
                        st.json(event["evidence"])
        with analysis:
            if info := d.get("analysis"):
                st.text(info["file"] + " / " + info["function"])
                st.write(f"Heuristic confidence · {info['heuristic_confidence']:.0%}")
                for key in ["facts", "hypothesis", "assumptions", "plan"]:
                    st.markdown("**" + key.title() + "**")
                    value = info[key]
                    st.text("\n".join(value) if isinstance(value, list) else value)
                st.json(d["paths"])
            else:
                st.info("Diagnosis pending")
            st.json(inp)
        with patch:
            if "diff" in d:
                st.text(d["explanation"])
                lines = d["diff"].splitlines()
                added = sum(line.startswith("+") and not line.startswith("+++ ") for line in lines)
                removed = sum(
                    line.startswith("-") and not line.startswith("--- ") for line in lines
                )
                with st.container(horizontal=True):
                    st.badge(f"+{added} additions", color="green")
                    st.badge(f"−{removed} deletions", color="red")
                mode = st.segmented_control(
                    "Code view",
                    ["Side by side", "Unified diff"],
                    default="Side by side",
                    key="diff_" + selected,
                )
                if mode == "Unified diff":
                    st.code(d["diff"], language="diff", line_numbers=True)
                else:
                    for col, key in zip(st.columns(2), ["before", "after"]):
                        col.markdown("**Original**" if key == "before" else "**Proposed**")
                        col.code(d[key], language="python", wrap_lines=True)
                    with st.expander("Full patch including regression test"):
                        st.code(d["diff"], language="diff", line_numbers=True)
            else:
                st.info("No proposed changes")
        with tests:
            if "test" in d:
                st.code(d["test"], language="python")
            results = d.get("tests", [])
            if results:
                labels = [
                    f"{i + 1:02}  {t['stage'].replace('_', ' ').title()}"
                    for i, t in enumerate(results)
                ]
                chart = go.Figure(
                    go.Bar(
                        x=[t.get("duration_s", 0) for t in results],
                        y=labels,
                        orientation="h",
                        marker_color=[
                            "#087D72"
                            if t["code"] == 0
                            else "#BD7211"
                            if i == 1 and t["code"] == 1
                            else "#B42336"
                            for i, t in enumerate(results)
                        ],
                        hovertemplate="%{y} · %{x:.3f} s<extra></extra>",
                    )
                )
                chart.update_layout(
                    height=80 + len(labels) * 32,
                    margin={"l": 0, "r": 8, "t": 5, "b": 0},
                    yaxis_autorange="reversed",
                    xaxis_title="Execution time (seconds)",
                )
                st.plotly_chart(chart, config={"displayModeBar": False})
            checks(results)
        with report:
            st.download_button(
                "Download incident JSON",
                json.dumps(row, indent=2),
                selected + ".json",
                "application/json",
            )
            st.json(row, expanded=False)
        if not d.get("approved") and state not in ("COMPLETED", "CANCELLED", "PR_CREATED"):
            if state == "AWAITING_APPROVAL" and d.get("verified"):
                reviewed = st.checkbox(
                    "I reviewed this diff and the verification results",
                    key="review" + selected + str(len(row["timeline"])),
                )
                if reviewed:
                    action(
                        path,
                        "approve",
                        "Approve dry run" if inp["dry_run"] else "Approve and open draft PR",
                        True,
                    )
                action(path, "cancel", "Reject patch")
            else:
                if state.endswith("FAILED") or state == "NEEDS_HUMAN_REVIEW":
                    action(path, "retry", "Retry repair")
                action(path, "cancel", "Cancel incident")


console()
