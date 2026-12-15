$ErrorActionPreference='Stop'
Push-Location -LiteralPath "$PSScriptRoot/.."
try {
    $python = '.venv/Scripts/python.exe'
    if (!(Test-Path $python)) { $python = '../../work/venv/Scripts/python.exe' }
    if (!(Test-Path $python) -or !(Test-Path 'incidentai.db')) {throw 'Use the original workspace.'}
    docker image inspect incidentai-runner:1 --format '{{.Id}}' | Out-Null
    if ($LASTEXITCODE) { throw 'Check Docker Desktop and runner image.' }
    & (Resolve-Path $python).Path -u -m app.integrations.publish_pagination --publish-approved 528b562bc0434472adae85abe0d54f97
    if ($LASTEXITCODE) {throw 'Check publish-pagination.log for the last completed step.'}
} finally {Pop-Location}
