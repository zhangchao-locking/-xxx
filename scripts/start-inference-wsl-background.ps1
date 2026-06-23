# Start inference-service on WSL in background (port 8005).
$ErrorActionPreference = "Stop"
Write-Host "Starting inference on WSL port 8005 (background)..."
Start-Process wsl -ArgumentList @(
  "-d", "Ubuntu-base", "bash", "-lc",
  "pkill -f 'uvicorn main:app.*8005' 2>/dev/null; sleep 1; cd /mnt/f/00/medical-imaging-platform/inference-service && export INFERENCE_MODE=real ALLOW_FALLBACK_TO_MOCK=false ORTHANC_URL=http://127.0.0.1:8042 ORTHANC_USERNAME=orthanc ORTHANC_PASSWORD=orthanc TOTALS_SEGMENTATOR_BACKEND=cli && /root/ts-venv39/bin/uvicorn main:app --host 0.0.0.0 --port 8005"
) -WindowStyle Hidden
Start-Sleep 10
try {
  $h = Invoke-RestMethod http://127.0.0.1:8005/health -TimeoutSec 8
  $h | ConvertTo-Json
} catch {
  Write-Warning "Inference not ready: $_"
}
