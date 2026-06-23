# Start research microservices locally (Windows host)
param(
    [string]$Root = "F:\00\medical-imaging-platform"
)

$services = @(
    @{ dir = "feature-service"; port = 8015; extra = @{ PLATFORM_ROOT = $Root } },
    @{ dir = "literature-service"; port = 8010; extra = @{} },
    @{ dir = "paper-agent-service"; port = 8011; extra = @{} }
)

foreach ($svc in $services) {
    $p = Get-NetTCPConnection -LocalPort $svc.port -State Listen -ErrorAction SilentlyContinue
    if (-not $p) {
        $wd = Join-Path $Root $svc.dir
        foreach ($k in $svc.extra.Keys) {
            Set-Item -Path "Env:$k" -Value $svc.extra[$k]
        }
        Start-Process python -WorkingDirectory $wd `
            -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", $svc.port `
            -WindowStyle Hidden
        Write-Host "Started $($svc.dir) on $($svc.port)"
    } else {
        Write-Host "$($svc.port) already listening"
    }
}

Start-Sleep 2
8010, 8011, 8015 | ForEach-Object {
    try { Write-Host "health $_ :" (Invoke-RestMethod "http://127.0.0.1:$_/v1/health").service } catch { Write-Host "ERR $_ : $($_.Exception.Message)" }
}

Write-Host "Ensure backend/.env has FEATURE_EXTRACTION_SERVICE_URL=http://127.0.0.1:8015"
Write-Host "Restart backend: .\scripts\restart-backend-8002.ps1"
