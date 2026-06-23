# Restart backend on 8002 (loads latest code e.g. artifacts route). Kills listener on 8002.
$conn = Get-NetTCPConnection -LocalPort 8002 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($conn) {
  Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
  Start-Sleep 2
}
Set-Location (Join-Path $PSScriptRoot "..\backend")
$env:SEGMENTATION_SERVICE_URL = "http://127.0.0.1:8005"
$env:SEGMENTATION_FALLBACK_STUB = "false"
Start-Process python -ArgumentList "-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8002" -WorkingDirectory (Join-Path $PSScriptRoot "..\backend") -WindowStyle Hidden
Start-Sleep 8
try {
  Invoke-RestMethod http://127.0.0.1:8002/health | ConvertTo-Json
  Invoke-RestMethod http://127.0.0.1:8002/health/ready | ConvertTo-Json -Depth 3
} catch {
  Write-Warning "Backend not ready yet: $_"
}
Write-Host "Ensure backend/.env has LITERATURE_SERVICE_URL, FEATURE_EXTRACTION_SERVICE_URL, PAPER_GENERATION_SERVICE_URL"