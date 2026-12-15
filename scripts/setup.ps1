$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
if (!(Test-Path .venv/Scripts/python.exe)) {
    if (Get-Command py -ErrorAction SilentlyContinue) { py -3.12 -m venv .venv }
    if (!(Test-Path .venv/Scripts/python.exe)) {
        & "$env:LOCALAPPDATA/Programs/Python/Python312/python.exe" -m venv .venv
    }
}
$python = '.venv/Scripts/python.exe'
& $python -m pip install -r requirements-dev.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
if (!(Test-Path .env)) {
    $key = & $python -c "import secrets;print(secrets.token_hex(32))"
    (Get-Content .env.example).Replace('APP_API_KEY=',"APP_API_KEY=$key") | Set-Content .env -Encoding ascii
}
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
docker build -f Dockerfile.runner -t incidentai-runner:1 .
if ($LASTEXITCODE) { throw 'Runner build failed. Check Docker Desktop.' }
