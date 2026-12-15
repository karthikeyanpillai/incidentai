# Codex engineering record

Codex developed the project in this workspace, inspected the initial environment, implemented the Python modules and dashboard, executed local tests and Docker builds, and diagnosed validation failures. The runtime provider is a separate subprocess in app/providers/codex.py. Development assistance and runtime inference are distinct.

## Reproduce

Use the native worker. The inspected installation was codex-cli 0.177.3. Run codex --version, codex exec --help, codex features list and codex login status. Sign in with codex login if needed. For API billing, provision a separate API key and use the CLI's own supported login flow shown by codex login --help. The example OPENAI_API_KEY field is reserved. The worker does not forward it to exec or automatically turn a subscription into API credits.

The [non-interactive guide](https://developers.openai.com/codex/noninteractive/) and [CLI reference](https://developers.openai.com/codex/cli/reference/) document exec, JSON output and schema-constrained responses. This implementation uses the installed CLI's --ephemeral, --ignore-user-config, --sandbox read-only, --skip-git-repo-check, --json, --output-schema and -o in a temporary directory. It disables shell_tool and unified_exec with --disable. Only a restricted environment is passed. If your CLI lacks these features, stop and review compatibility. Keep sandboxing enabled.

## Demonstration stages

| Stage | What to show |
|---|---|
| Understand | Filtered repository symbols, small source files, tests, manifests and sanitized incident reach Codex. |
| Plan | Analysis schema separates facts, assumptions and heuristic confidence. |
| Design | The selected function and plan narrow the change. |
| Build | Codex emits a unique old substring, replacement and explanation. |
| Test | A separate earlier model call wrote the test. Docker proves red before the replacement and green afterward. |
| Debug | Failed candidate evidence returns to the next repair call. Automated tests exercise bounded retries. |
| Review | AST and diff restrictions, baseline comparison, Ruff, Bandit and reviewer controls. |
| Automate | A live approval queues the draft PR. Publication was tested against mocked GitHub responses. |

These are demonstration categories. See the [challenge overview](https://www.geeksforgeeks.org/build-with-codex-access-code) and [additional measured sessions](../demo/checkout/README.md). Historical settings are unknown for the original calls.

## Observations

[Captured local run](evidence/codex-discount.json) records the actual CLI results for synthetic incident a3544aa0648a4a07baa2d01b3076d6b4. The baseline passed five tests. GET /discount?price=100&percent=20 returned 20 instead of 80. The generated regression failed on that assertion. Codex replaced the expression with price minus the discount. One isolated regression and six suite tests then passed. Ruff and Bandit exited zero. The dry run ended at AWAITING_APPROVAL. No external branch was created.

Earlier trials caught unsorted imports and a generated test outside policy. The final prompt spells out import grouping, simple assignments and status checks. Model output is nondeterministic. Dashboard usage reflects actual turn.completed events when available. It does not estimate pricing. MockProvider makes no inference calls.
