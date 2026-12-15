# Engineering log
0. Empty workspace. No existing implementation. Git 2.56.1, Docker CLI 29.10.1 initially offline, Codex CLI 0.177.3, system Python 3.13.9.
Plan: establish API and persistence, add orchestration and providers, gate publication on isolated verification, then exercise dashboard and scenarios.

## Implementation and validation

- Phase 1. Created a new Git repository, validated settings, SQLAlchemy storage, migration 001, FastAPI health, readiness, request limits, correlation IDs and error envelopes. Python 3.12.9 was available outside the launcher listing.
- Phase 2. Added intake, duplicate detection, versioned transitions, worker leases and provider contracts. First foundation and agent run passed 7 tests.
- Phase 3. Verified codex-cli 0.177.3 and official non-interactive documentation. Implemented read-only schema-bound generation, mock fixtures and optional local summarization. Actual Codex inference used the existing CLI login.
- Phase 4. Built the runner image. First policy run passed 14 tests. Initial Docker runs exposed invalid JSON parsing on 500 responses and inconsistent import grouping. Corrected assertions and added a project-specific Ruff import configuration for the fixture. All five scenarios subsequently passed isolated regression, suite, lint and security checks.
- Phase 5. Implemented signed webhook receipts, issue retrieval, Git trees, commits, branches and draft PRs. Tested REST behavior with mocks. No remote writes, real webhook delivery or production credentials used.
- Phase 6. Streamlit 1.68, Plotly and HTTPX console. Native API health, readiness, docs, schema and Streamlit health returned 200. AppTest initially used an isolated test key and received 401. Corrected the opt-in UI test to read the matching local key. Live dashboard test passed.
- Phase 7. Native worker persisted five mock candidates and one Codex candidate awaiting review. A subsequent hardened Codex run in a separate database passed and is archived in docs/evidence. An intermediate generated test was blocked by policy. Prompt and AST validation now support simple status assertions. No automatic approvals.
- Phase 8. Built incidentai-runner:1 and incidentai:local. Compose validated all three services and processed the discount sample to AWAITING_APPROVAL. Stopped the validation stack and checked native loopback services again.

## Final checks on Windows

| Check | Actual result |
|---|---|
| RUN_DOCKER=1 and CHECK_UI=1, python -m pytest -q --cov=app --cov-report=term-missing --cov-fail-under=85 | 38 passed, 1 warning, 38.39 seconds |
| Application coverage | 91.08%, 751 statements, 67 missed. Excludes dashboard and scripts. |
| Ruff | Passed |
| Bandit on app, dashboard and scripts | 0 high, 0 medium, 10 low. B404 imports, B603/B607 process invocation, B606 fixed runner exec. No suppressed Bandit tests. Use trusted PATH, CLI and runner image. |
| pip-audit --local in validation environment | No known vulnerabilities found at scan time. Does not audit OS packages or guarantee future dependency versions. |
| Live Codex discount | Baseline 5 passed, regression failed as expected, patched regression 1 passed, full suite 6 passed, Ruff and Bandit exit 0. |
| Docker | Both builds passed, isolated tests passed, Compose API healthy and worker processed a real mock-mode job. |

The warning is Starlette's deprecation of HTTPX-backed TestClient. Investigate its suggested client migration before upgrading. The checks ran directly in isolated environments, not through a clean-machine execution of every PowerShell wrapper. CI is authored but has not run on GitHub.

## Outstanding work

- Live GitHub writes require a separately authorized staging repository, token, reviewed diff and explicit approval. Never auto-merge.
- The optional Ollama path has a mocked contract test. No local model or PostgreSQL server was provisioned.
- Operators should restrict access to trusted individuals. Repository compatibility is limited to the documented Python layout. The shared key, Docker daemon privileges and heuristic checks need further work before multi-user deployment.
- Ready for a local hackathon walkthrough. Verify contest rules and licensing separately. No submission or production deployment has been made.

## Private sandbox run · 14 December 2026

Created karthikeyanpillai/incidentai-pr-sandbox and seeded service.py and tests/test_service.py on main at 4fd4820182ac5cb9ad56c1cf9029158787bd4f0b. The GitHub connector read both files back. Their Git blob IDs matched the native worker's built-in Python inputs. Used that local snapshot with Codex and dry-run mode because the application had no GitHub token. This exercise did not validate direct worker REST authentication.

Incident 6695e0df518b4a7d97ad90a302385df5 reached AWAITING_APPROVAL on attempt one. Five baseline tests passed. The generated assertion observed 20 instead of 80. Patched regression and all six tests passed with one warning. Ruff, Bandit and git apply --check passed. No repair branch pushed or PR opened. Recheck the pinned base before publication after separate approval.

## Approved sandbox publication

With explicit user approval, the GitHub connector published commit a6207332a1c121d99af8c34df20af881c5847e2e on incidentai/fix-6695e0df518b4a7d97ad90a302385df5 and opened [draft PR #1](https://github.com/karthikeyanpillai/incidentai-pr-sandbox/pull/1). GitHub readback showed open, draft, unmerged, two files changed, and main unchanged at 4fd4820182ac5cb9ad56c1cf9029158787bd4f0b. Both published files matched the verified candidate byte for byte and the existing tests were unchanged. No push or pull_request Actions runs were reported. Verification evidence comes from the isolated pre-publication run. Publication occurred outside the dry-run worker.

## Direct REST follow-up

Configured the local repository slug and kept dry run and human approval enabled. Linked PR #1 from the prior publication record on the completed incident. No connector calls or remote changes were made in this phase. Added a read-only reconciliation command and dashboard provenance. The in-process Streamlit AppTest used the actual FastAPI app and local database, showing one PR, the correct URL and pending REST status. Local pytest with coverage passed 39 tests with 88.55% app coverage, six opt-in skips and one deprecation warning. Seven new tests exercise HTTPX requests with a mock transport, including permission failure, drift, wrong head repository, merged PR, tampering and missing isolation. Ruff passed. Bandit reported no medium or high findings.

Direct remote validation is incomplete. No GITHUB_TOKEN was available, DNS to api.github.com failed, the host policy rejected network escalation and Docker engine access was denied. Run scripts/verify-pr1.ps1 from the original project directory on an authorized host as described in docs/api.md. No new Codex run, live REST publication or merge was performed.

## PR #1 PowerShell diagnostics
No historical transcript was available. Reproduced a wait during noninteractive execution. Updated the PowerShell launcher to reject unavailable private input and resolve its interpreter explicitly. Added an ignored verify-pr1.log with stage labels, HTTP status guidance and Docker outcomes. The verifier never records token text, response bodies or headers in this log. Direct network and Docker access are denied to this shell. Dashboard inspection confirmed the pending link. Local tests passed 41 with 6 opt-in skips and 89.23% application coverage. New CLI tests used a simulated HTTP transport and checked credential omission. Ruff checks and formatting passed, with no medium/high Bandit findings.

## Live REST verification completed · 14 December 2026, 23:09:44 IST
The first logged interactive attempt received GitHub HTTP 401 before any Docker work. The credential was rejected. Its exact cause cannot be inferred from the response. Added private input validation and retries for malformed pastes. The subsequent interactive attempt authenticated successfully through direct HTTPX requests. PR #1 remained an open unmerged draft before and after replay. Main 4fd4820 and head a620733 matched the approved files. Baseline 5 passed. Regression on baseline failed as expected (20 instead of 80). Repaired regression 1 passed. Full suite 6 passed with one warning. Ruff and Bandit exited zero. Reconciliation took 25.766 seconds. Streamlit AppTest using FastAPI and the persisted database confirmed replayed, one draft PR, the correct link and success message. Latest local project tests passed 42 with 6 environment-dependent skips and 89.01% app coverage. No GitHub connector, publication, merge or write-permission test was used in this replay.

## 15 December 2026 · second incident preparation
The prior run stopped before token entry and no direct REST pagination job was persisted. Restarted Docker Desktop and added checks for the installed runner and Codex login before the private prompt. The GET-only preparation command checks the repository role and PR reads. Actual writes remain gated on explicit approval. Added verification of the final tests/test_pagination.py layout during reconciliation as well as during initial preparation. Local validation passed 49 tests with six opt-in skips, one deprecation warning and 88.07% application coverage. Ruff lint and formatting passed. Bandit reported no medium or high findings. No remote write was attempted.

## Direct REST pagination candidate · 15 December 2026
Incident 528b562bc0434472adae85abe0d54f97 reached AWAITING_APPROVAL at 07:51:10 UTC using Codex against main 4fd4820182ac5cb9ad56c1cf9029158787bd4f0b. Direct private repo and PR reads succeeded. The account reported push access. No token write was attempted. Five baseline tests passed, the new assertion failed with [] instead of [3], and the patched regression passed. Both suite layouts passed six tests with a warning. Ruff, Bandit and git apply --check succeeded. Streamlit AppTest confirmed the exact saved diff and review checkbox. Three subsequent HTTP 404 responses occurred at the initial repository request, before job creation. Verify the token owner, selected private repository and current base before any separately approved publication. No branch or PR created for this incident.

## Approved pagination publication · 15 December
Recorded explicit approval for the pinned pagination candidate and its two SHA-256 file digests. The dedicated direct REST publisher checks main, branch identity, the exact diff, draft status and an existing PR before replay. Shared services remain in dry run. Tested mocked fresh creation, idempotent retry, branch-only recovery, base drift and tamper or approval failures. Local suite passed 54 tests with 6 skips, 1 warning and 87.11% coverage. Ruff lint and format passed. Bandit reported no medium or high findings. No token was persisted. Live publication requires an authenticated session.

## 2026-12-15 — Pagination publication complete
Direct REST created draft [PR #2](https://github.com/karthikeyanpillai/incidentai-pr-sandbox/pull/2) at 1dd6f6ab9be9c8320bcc4f5976bbe57df2e3b288. Remote file comparison and Docker replay passed at 08:11:54 UTC. Baseline 5 passed, regression failed as expected then passed, both suites 6 passed with one warning each. Ruff and Bandit passed. Streamlit AppTest with the FastAPI TestClient and persisted database showed two drafts, the correct PR #2 link and successful replay. No merge performed. Next step is human review.

## Private source release — 2026-12-15
Reviewed 92 tracked paths. Ruff passed. Pytest reported 54 passed, 6 skipped, 1 warning, 87.11% coverage. Bandit reported 10 low, zero medium or high. Docker and live UI cases require their respective environments. Remote CI pending.

## December 15 · Measured checkout experiment and dashboard review
Captured two successful read-only Codex CLI sessions with gpt-6.3-astra at medium and low effort. The new checkout test requires the Docker runner. The managed shell denied Docker access. Hosted CI is the execution gate. Local pytest returned 55 passed, 7 skipped and one warning at 87.11% app coverage. Ruff passed. Bandit found 10 low and zero medium or high issues. Browser smoke checks selected Reproduce and Unified diff on the saved pagination record. Five screenshots and a nine-page evidence pack accompany the original narrated demo. Both sandbox drafts remain private.
