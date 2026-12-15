$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot/.."
$env:PATH="$(Resolve-Path .venv/Scripts);$env:PATH"
ruff check .
if ($LASTEXITCODE) {throw 'Lint failed'}
$env:RUN_DOCKER='1'
python -m pytest --cov=app --cov-report=term-missing --cov-fail-under=85
if ($LASTEXITCODE) {throw 'Tests failed'}
bandit -r app dashboard scripts -ll
if ($LASTEXITCODE) {throw 'Security check failed'}
python -m pip_audit --local
if ($LASTEXITCODE) {throw 'Audit failed'}
docker build -t incidentai:local .
if ($LASTEXITCODE) {throw 'Image build failed'}
