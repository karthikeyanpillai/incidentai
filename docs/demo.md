# Demonstration guide

## Five reproducible incidents

From the root, submit one case with `.\.venv\Scripts\python.exe demo/run_demo.py --case discount`, changing the final word as needed. Requests below run against FastAPI in isolated TestClient instances. Source lives in demo/buggy_app/service.py. See demo/sample_incidents/{case}.json for the complete envelope and demo/cases.json for the exact regression source and mock patch.

| Case | Reproduce with GET | Buggy result | Expected assertion |
|---|---|---|---|
| divide | /divide?denominator=0 | 500 division by zero | status 400 |
| profile | /profile | 500 missing nickname | 200 and JSON "Guest" |
| discount | /discount?price=100&percent=20 | 20 | 200 and JSON 80 |
| average | /average | 500 empty divisor | 200 and JSON 0 |
| page | /page?start=2 | [] | 200 and JSON [3] |

Each case starts from the same unpatched source. The original five tests must pass, the new assertion must fail, then the single regression and six-test suite must pass, followed by Ruff and Bandit. For a real run add --provider codex and use the native logged-in worker. No credentials are needed for the mock model. Docker must be prepared for either path.

## Three minutes on stage

**0:00–0:30** Show the discount request. A customer should pay 80 but the API returns 20. The original suite was green because its only discount example used 50 percent, where the amount saved and price paid coincide.

**0:30–1:00** Choose the discount sample and switch to Codex. Keep Dry run selected. Submit and point to the persisted incident ID. Explain that repeated submissions reopen the same evidence. Use an existing verified run if connectivity is unreliable and identify it as a previous run.

**1:00–1:35** Open Diagnosis. Point out the file and function, source evidence and heuristic confidence. Show the generated HTTP regression and the failing assertion. Explain why an import failure would stop the workflow.

**1:35–2:10** Open Changes. Compare the single expression and new test. Show the original five tests, failing regression, passing regression and six passing suite tests in Checks. Show Ruff and Bandit results.

**2:10–2:40** Show the provider label, recorded call timing and approval gate. Explain the configured draft flow and that the published integration was tested with mocks. Avoid live writes. Demonstrate rejection or dry-run approval only on a disposable rehearsal record.

**2:40–3:00** Download the JSON report. Close on the evidence chain and the distinction between a verified candidate and production recovery.

## 30-second pitch

A discount endpoint charged the wrong price, yet every existing test passed. IncidentAI gave Codex the report and source, generated a test that exposed the mistake, and checked a one-line fix in isolated containers. The reviewer sees the failed assertion, passing suite, security checks and exact diff together. A verified change can become a draft pull request only after a person approves it.

## Submission draft

IncidentAI is a local Python engineering assistant for moving from error reports to reviewable changes. It joins structured Codex reasoning with a persistent job worker, test-first Docker verification and a human-controlled GitHub draft workflow. A real discount calculation repair and five deterministic examples demonstrate the approach. The system fails closed when it cannot reproduce a bug or establish isolation. Remote publication was tested with mocks. Contest eligibility and rules require a separate review.

**GitHub description**

IncidentAI turns Python incident reports into regression tests and small Codex patches. Docker verifies the failure and repair. Streamlit shows the evidence before a human approves a draft GitHub pull request.

**Suggested captures**

1. Overview with provider labels and actual metrics.
2. Diagnosis with the affected function and assumptions.
3. Failing assertion showing 20 versus 80.
4. One-line change alongside the added regression.
5. Suite and security results with the approval control.
6. JSON report and timeline. Redact private information before sharing.

## Interview explanation

The API stores a normalized incident and durable work marker in one transaction. A worker claims it with an optimistic version check, reads a pinned snapshot and requests structured outputs from a read-only CLI. The regression stays fixed while patch candidates change. Independent containers prevent filesystem state from leaking between checks. Human approval separates inference from repository publication. The main trade-off is limited project compatibility in exchange for a small, auditable execution environment.

## Twenty judge questions

1. **What did Codex actually do?** It diagnosed the discount fault, wrote the regression and produced the replacement expression.
2. **Why did existing tests miss it?** At 50 percent the original and expected calculations coincide.
3. **How do you prove reproduction?** Pytest must report the named failing regression and an assertion, after a green baseline.
4. **What if dependencies are missing?** A broken baseline or collection error blocks verification.
5. **Can Codex rewrite a failing test?** The worker fixes the regression before patch generation and admits only one source replacement.
6. **What if the repair fails?** The next candidate receives feedback, up to three default attempts.
7. **What if the hypothesis is wrong?** The checks can reject it. A human must still assess semantic relevance.
8. **Is confidence calibrated?** No. It is a heuristic.
9. **Why a database queue?** It survives process exits without a separate broker.
10. **How are duplicate reports handled?** A fingerprint and request or delivery receipts return the original incident.
11. **How are races handled?** Row version checks reject stale commits and expired leases trigger review.
12. **Is there a host fallback?** No. Missing isolation prevents verification.
13. **What credentials reach the tests?** None are forwarded. Only selected Python files enter the runner.
14. **Can the model install dependencies?** No. The runner has a fixed image and disabled networking.
15. **Can it merge?** No merge operation exists.
16. **What if main moves?** Publication checks the base again and stops on drift.
17. **What works offline?** The five mock repairs with real Docker checks after installation.
18. **Which repositories work?** Small Python projects with compatible dependencies and tests under tests/.
19. **What has been tested remotely?** Codex inference ran live. GitHub publication used mocked responses.
20. **What is the next milestone?** Independent reviewer identities and isolated worker hosts, followed by an authorized end-to-end GitHub staging trial.
