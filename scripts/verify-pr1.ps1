$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath "$PSScriptRoot/.."
try {
    $log = Join-Path $PWD 'verify-pr1.log'
    Add-Content -LiteralPath $log -Encoding UTF8 -Value "$([datetime]::UtcNow.ToString('o')) PowerShell launcher started"
    Write-Host "Read-only verification. Diagnostic log: $log"
    $python = '.venv/Scripts/python.exe'
    if (!(Test-Path $python)) { $python = '../../work/venv/Scripts/python.exe' }
    if (!(Test-Path $python)) {throw 'Run setup.ps1 first'}
    if (!(Test-Path 'incidentai.db')) {throw 'Use the original workspace containing the incident database.'}
    if (([Environment]::GetCommandLineArgs() -contains '-NonInteractive' -or [Console]::IsInputRedirected) -and !$env:GITHUB_TOKEN -and !(Select-String -LiteralPath .env -Pattern '^GITHUB_TOKEN=\S+' -Quiet)) {
        Add-Content -LiteralPath $log -Encoding UTF8 -Value 'STOP: Hidden token entry requires an interactive terminal.'
        throw 'Open an interactive PowerShell window for private token entry.'
    }
    & (Resolve-Path $python).Path -u -m app.integrations.reconcile 6695e0df518b4a7d97ad90a302385df5 1
    if ($LASTEXITCODE) {
        Add-Content -LiteralPath $log -Encoding UTF8 -Value "Verifier exited with code $LASTEXITCODE"
        throw "Verification incomplete. See $log"
    }
} finally {
    Pop-Location
}
