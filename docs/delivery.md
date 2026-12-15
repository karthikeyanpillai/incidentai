# Engineering handoff

## Repository map

```text
IncidentAI/
  AGENTS.md  README.md  PROGRESS.md  LICENSE
  pyproject.toml  requirements*.txt  alembic.ini  .env.example
  Dockerfile  Dockerfile.runner  docker-compose.yml  .dockerignore
  .github/workflows/ci.yml  .streamlit/config.toml
  app/
    main.py  config.py
    agents/         intake, repository, root_cause, test_generator, repair, verifier, reporter
    api/            incidents, webhooks, metrics
    orchestration/  state_machine, workflow, worker
    providers/      base, codex, local, mock
    integrations/   github
    security/       sandbox, policies, redaction
    database/       SQLAlchemy records and sessions
    schemas/        Pydantic inputs and outputs
  dashboard/app.py
  demo/             buggy_app, cases.json, sample_incidents, run_demo.py
  docs/             architecture, api, codex_usage, security, demo, evidence
  migrations/       Alembic environment and revision 001
  scripts/          setup, start, validate, stop-preview, runner
  tests/            unit, integration, security, e2e
```

The native Windows preview was started with an isolated Python 3.12.9 environment under work. Six dry-run candidates were persisted in the local SQLite database. The preview listens on [8501](http://127.0.0.1:8501) with [API documentation on 8000](http://127.0.0.1:8000/docs). To stop this initial preview when idle run `.\scripts\stop-preview.ps1` from the original project. Its local process record is excluded from the archive. For normal startup and setup follow [README](../README.md). Stop a normal start.ps1 session with Ctrl+C.

The portable archive contains source and synthetic evidence only. Run setup and seed it with demo/run_demo.py. Configuration, virtual environments, runtime state, Git metadata and credentials are excluded. The source uses an MIT license as a suggested default. Review licensing before public distribution.

[Engineering results](../PROGRESS.md) · [Security review](security.md) · [Presentation materials and Q&A](demo.md) · [Actual Codex report](evidence/codex-discount.json)
