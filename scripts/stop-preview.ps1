# Only stop the three locally launched preview processes with matching creation times.
$ErrorActionPreference='Stop'
$record=Join-Path $PSScriptRoot '../.preview.json'
if (!(Test-Path $record)) { Write-Host 'No preview session recorded.'; return }
foreach ($item in (Get-Content $record -Raw | ConvertFrom-Json)) {
    $process=Get-Process -Id $item.Id -ErrorAction SilentlyContinue
    if ($process -and $process.ProcessName -eq 'python' -and
        $process.StartTime.ToUniversalTime().Ticks -eq ([datetime]$item.StartTime).ToUniversalTime().Ticks) {
        Stop-Process -InputObject $process
    }
}
