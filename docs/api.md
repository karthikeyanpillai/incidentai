# API guide

Swagger at /docs and schema at /openapi.json are public, as are GET /health and /ready. All /api/v1 routes require X-API-Key except the signed webhook. JSON errors contain error. Check X-Request-ID for correlation. The default body limit is 65,536 bytes. Paginate with limit (1–100) and offset.

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$key = (Get-Content .env | Where-Object { $_ -like 'APP_API_KEY=*' }) -replace '^APP_API_KEY=',''
$headers = @{'X-API-Key'=$key}
$inputJson = Get-Content demo/sample_incidents/discount.json -Raw
$r = Invoke-RestMethod "$api/incidents" -Method Post -Headers $headers -ContentType application/json -Body $inputJson
Invoke-RestMethod "$api/incidents/$($r.id)/timeline" -Headers $headers
```

POST /incidents returns 202 and accepts a JSON string or title, description, stack_trace, logs, severity, provider, dry_run, repository and optional positive issue number. Use codex for custom evidence or remote issues. For raw JSON strings configure AI_PROVIDER=codex. Exact mock samples only. Idempotency-Key can identify a request. Reusing a key with different content returns 409.

GET /incidents, /incidents/{id}, /incidents/{id}/timeline, /analysis, /diff and /tests (the last three under the same incident) expose the audit record. GET /metrics supplies aggregates. POST /incidents/{id}/retry, /cancel or /approve with an empty object. Cancellation doubles as rejection. A live approval queues publication. Poll the incident for its PR URL.

POST /webhooks/github requires X-GitHub-Event, X-GitHub-Delivery and X-Hub-Signature-256 calculated over the exact body with the shared secret. Only issues opened in the configured repository create jobs.

## Reconcile an existing approved draft using REST

Use the original Windows workspace with its local incident database. The portable archive excludes that database. Open PowerShell from the IncidentAI directory and run:

```powershell
.\scripts\verify-pr1.ps1
```

Use a fine-grained token restricted to karthikeyanpillai/incidentai-pr-sandbox with Contents and Pull requests read access. Keep DRY_RUN and REQUIRE_HUMAN_APPROVAL enabled. If GITHUB_TOKEN is absent the command prompts privately and discards the value on exit. It needs outbound HTTPS to api.github.com, Docker Desktop and the previously built incidentai-runner:1 image.

The CLI uses HTTPX GET requests only. It checks the repo, main, the incident branch, both commit IDs, the parent relationship, the exact two-file change and the contents of the Python snapshots. The pinned base is 4fd4820182ac5cb9ad56c1cf9029158787bd4f0b and the head is a6207332a1c121d99af8c34df20af881c5847e2e. It requires an open, unmerged draft. A matching readback stores rest_matched. Docker then verifies the baseline, regression failure, repaired regression, suite, Ruff and Bandit. A final PR readback gates replayed. Results are stored in data.github_sync and timeline events. This is a point-in-time readback. The dashboard preserves the original dry-run record and timing. The replay checks the actual published candidate without generating another patch, publishing another branch or merging. A successful replay does not validate remote write permissions.

## Second incident preparation

Run scripts/prepare-pagination.ps1 in the original local sandbox workspace. Use a one-day fine-grained token restricted to incidentai-pr-sandbox. Select Contents and Pull requests read/write, plus automatic read-only metadata. The CLI accepts a session-only token without writing it to .env. Keep DRY_RUN=true and REQUIRE_HUMAN_APPROVAL=true for the services. The preparation command uses only GitHub REST GET operations. It captures repository access and the reported account push role, which does not prove effective write grants for the token.

A dedicated worker invocation reserves one local incident intended for later live publication. It reads the pinned main snapshot, asks Codex to diagnose, generate a regression and patch, and uses the Docker gates. For isolated checks the test runs under the fixed runner filename. The additional publication_suite checks the final layout with tests/test_pagination.py so this PR does not reuse PR #1's regression path. The final base must still match. The worker stops at AWAITING_APPROVAL and discards its session credential. This command cannot publish. An approved separate write and readback are required to validate actual remote write permissions.
