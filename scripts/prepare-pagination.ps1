$ErrorActionPreference='Stop'
Push-Location -LiteralPath "$PSScriptRoot/.."
try {
    $python = '.venv/Scripts/python.exe'
    if (!(Test-Path $python)) { $python = '../../work/venv/Scripts/python.exe' }
    if (!(Test-Path $python) -or !(Test-Path 'incidentai.db')) { throw 'Use the original IncidentAI workspace.' }
    if ([Console]::IsInputRedirected -or [Environment]::GetCommandLineArgs() -contains '-NonInteractive') { throw 'Run from an interactive PowerShell window.' }
    $log = Join-Path $PWD 'prepare-pagination.log'
    Add-Content -LiteralPath $log -Encoding UTF8 -Value "$([datetime]::UtcNow.ToString('o')) Checking Docker and Codex."
    docker image inspect incidentai-runner:1 --format '{{.Id}}' | Out-Null
    if ($LASTEXITCODE) {
        Add-Content -LiteralPath $log -Encoding UTF8 -Value 'STOP: Docker or incidentai-runner:1 unavailable.'
        throw 'Wait for Docker Desktop, then check docker image inspect incidentai-runner:1.'
    }
    codex login status
    if ($LASTEXITCODE) {
        Add-Content -LiteralPath $log -Encoding UTF8 -Value 'STOP: Codex login required.'
        throw 'Run codex login first.'
    }
    & (Resolve-Path $python).Path -u -m app.integrations.prepare_pagination
    if ($LASTEXITCODE) {throw 'Preparation incomplete. No publication attempted.'}
} finally { Pop-Location }
