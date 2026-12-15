# IncidentAI
**From application failure to verified pull request**

A stack trace rarely tells an on-call engineer whether a suggested fix works. IncidentAI turns a reported Python failure into a test, proves the test fails, and evaluates a small replacement in fresh containers. The operator sees the full diff and evidence before deciding whether to create a draft GitHub PR.

[Real Codex evidence](docs/evidence/codex-discount.json) · [Validation log](PROGRESS.md) · [Demo script](docs/demo.md) · [Security boundaries](docs/security.md)

## Quick start on Windows

Use PowerShell from the IncidentAI directory, Python 3.12, Git on PATH and Docker Desktop running Linux containers. Initial setup downloads dependencies and builds the runner. Kiro and VS Code can select .venv/Scripts/python.exe.

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

Setup generates a random operator key in an ignored .env if absent, preserves existing settings and runs migrations. If PowerShell blocks local scripts, follow your organization's signing policy or run the equivalent commands below.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) {
    $key = .\.venv\Scripts\python.exe -c "import secrets;print(secrets.token_hex(32))"
    (Get-Content .env.example).Replace('APP_API_KEY=',"APP_API_KEY=$key") | Set-Content .env -Encoding ascii
}
.\.venv\Scripts\python.exe -m alembic upgrade head
docker build -f Dockerfile.runner -t incidentai-runner:1 .
```

If the Windows launcher misses the installed interpreter, replace `py -3.12` with `& "$env:LOCALAPPDATA/Programs/Python/Python312/python.exe"`. To diagnose individual processes, run these in separate terminals instead of start.ps1.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m app.orchestration.worker
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address=127.0.0.1 --server.port=8501
```

Open [Dashboard](http://127.0.0.1:8501), [Swagger](http://127.0.0.1:8000/docs), [Health](http://127.0.0.1:8000/health) or [Database readiness](http://127.0.0.1:8000/ready). Keep these ports local. The dashboard uses the operator key on the server and anyone who can reach it can act as the reviewer.

## Demonstrate a repair

In a second terminal run one of the following, or choose **New incident** and a built-in example. The offline path requires the prepared Docker image and no model credentials. Mock uses fixed examples and real checks. Keep mock fields unchanged.

```powershell
.\.venv\Scripts\python.exe demo/run_demo.py --provider mock
codex --version
codex login status
# Run codex login interactively if needed
.\.venv\Scripts\python.exe demo/run_demo.py --provider codex --case discount
```

Codex runs through the local CLI using its own login. A ChatGPT login does not establish an API credit balance. Read [Codex setup and evidence](docs/codex_usage.md) before sending repository content. Identical submissions return the existing record. For a fresh rehearsal set DATABASE_URL to a new SQLite file, migrate it and restart both processes.

Review **Diagnosis**, **Changes** and **Checks**. A red regression must precede a green regression. Approval in dry run records a decision only. Completion refers to the workflow, never deployment or confirmed recovery of a live service.

## Architecture

```mermaid
flowchart LR
  UI[Streamlit and Plotly] --> API[FastAPI and Pydantic]
  GH[GitHub issue hook] --> API
  API <--> DB[(SQLAlchemy and SQLite)]
  DB <--> W[Leased worker]
  W --> P[Read-only Codex or mock]
  W --> L[Optional Ollama summary]
  W --> S[Policy checks and Git diff]
  S --> R[Networkless Docker runners]
  W -->|verified and approved| G[GitHub draft PR]
```

```mermaid
sequenceDiagram
  participant O as Operator
  participant A as API
  participant W as Worker
  participant C as Codex
  participant D as Docker
  O->>A: Submit incident
  A-->>O: Persisted ID
  W->>A: Claim job via shared database
  W->>C: Filtered sources and incident
  C-->>W: Diagnosis and regression
  W->>D: Baseline and expected failure
  loop Bounded repair
    W->>C: Request scoped replacement
    W->>D: Regression, suite, Ruff, Bandit
  end
  W-->>A: Persist evidence and state
  A-->>O: Review verified candidate
  O->>A: Approve or reject
  opt Live mode and approval
    W->>GitHub: Pin base and create draft PR
  end
```

The API and worker exchange records through SQLAlchemy. Alembic owns the schema. HTTPX handles REST calls. The UI refreshes every five seconds. See [architecture](docs/architecture.md) and [API examples](docs/api.md).

## Compose

After setup, stop native processes. Compose uses a separate named volume, fixed loopback ports and a trusted worker with control of the Docker daemon. Only use it on a dedicated local development engine. The supplied Compose worker supports the mock demo. Use the native worker for your installed Codex login.

```powershell
docker compose up --build -d --wait
.\.venv\Scripts\python.exe demo/run_demo.py --case discount
docker compose logs --tail 20 worker
docker compose down
```

The volume survives down. The runner image must be built separately as above. Never attach the daemon socket to a test container. PostgreSQL is optional for native use. Install `psycopg[binary]`, point DATABASE_URL at a protected `postgresql+psycopg://` database, then migrate. PostgreSQL has not been validated here.

## GitHub setup

Only connect an authorized small Python repository with a tests/ directory. Set GITHUB_REPO to owner/name and GITHUB_TOKEN to a fine-grained token scoped to that repository. Use metadata and contents read plus issues read for intake. For publication grant contents and pull requests write. Set a strong GITHUB_WEBHOOK_SECRET and configure signed GitHub **Issues** events at the webhook route behind your own authenticated TLS ingress. Keep the dashboard private. Webhooks always request dry runs.

For a live draft, set DRY_RUN=false, restart API and worker, submit the exact https://github.com/owner/name URL with Codex and uncheck Dry run. Review results and approve explicitly. A changed base or failure halts publication. The worker creates incidentai/fix-{id} from the pinned base and never merges. No remote write is needed for the demo.

## Validation and limitations

```powershell
.\scripts\validate.ps1
# Fast checks without Docker
.\.venv\Scripts\python.exe -m pytest -q
```

Use RUN_DOCKER=1 for isolated tests. CHECK_UI=1 additionally needs a running API seeded with a verified example and a matching local .env. CI builds both images, checks coverage, lints, scans and audits dependencies. The project is a local engineering demonstration. It cannot prove arbitrary code safe or business requirements correct. See [security](docs/security.md).

| Symptom | Recovery |
|---|---|
| 401 | Ensure API and dashboard read the same APP_API_KEY of at least 24 characters. Restart after edits. |
| 503 or missing table | Run Alembic from the project root using the same database URL. |
| Queued indefinitely | Check worker output, database URL and migrations. |
| IsolationError | Start Docker Desktop, check docker info and rebuild the runner. Retry manually. |
| Codex failure | Check CLI flags, login, timeouts and workspace access. Review blocked output. |
| Worker interrupted | Expired leases enter review. Inspect GitHub for partial writes before any manual recovery. |

Future work includes dedicated isolated worker hosts, reviewer identities, stronger semantic test matching, dependency-specific trusted images, and GitHub reconciliation after partial publication.

## Verified sandbox repairs

| Draft | Regression | Docker replay |
|---|---|---|
| [Discount calculation](https://github.com/karthikeyanpillai/incidentai-pr-sandbox/pull/1) | Expected 80, received 20 | 6 passed |
| [Pagination](https://github.com/karthikeyanpillai/incidentai-pr-sandbox/pull/2) | Expected the final item, received an empty list | 6 passed |

The links require private sandbox access. Both repairs passed Ruff and Bandit. The pagination run also verified direct GitHub REST publication and replayed the published files. These results describe the sandbox runs, separate from this repository's CI.
