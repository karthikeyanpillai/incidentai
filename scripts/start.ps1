$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot/.."
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$settings = & $python -c "from app.config import cfg;print(cfg.app_host,cfg.app_port,cfg.dashboard_port)"
if ($LASTEXITCODE) {throw 'Invalid configuration'}
$address,$port,$dashboard = $settings.Split(' ')
$children = @()
try {
    $children += Start-Process $python -ArgumentList "-m uvicorn app.main:app --host $address --port $port" -WindowStyle Hidden -PassThru
    $children += Start-Process $python -ArgumentList '-m app.orchestration.worker' -WindowStyle Hidden -PassThru
    Write-Host "API http://${address}:$port/docs   Dashboard http://127.0.0.1:$dashboard"
    & $python -m streamlit run dashboard/app.py --server.address=127.0.0.1 --server.port=$dashboard
} finally {
    foreach ($child in $children) { if (!$child.HasExited) { Stop-Process -Id $child.Id } }
}
