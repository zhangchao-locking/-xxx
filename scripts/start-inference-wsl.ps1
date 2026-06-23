# Start inference-service on WSL Ubuntu-base (port 8005, strict real mode).
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path $PSScriptRoot -Parent
$InferenceDir = Join-Path $ProjectRoot "inference-service"

Write-Host "Starting inference on WSL port 8005..."
wsl -d Ubuntu-base bash -lc @"
cd /mnt/f/00/medical-imaging-platform/inference-service && \
export INFERENCE_MODE=real ALLOW_FALLBACK_TO_MOCK=false \
ORTHANC_URL=http://127.0.0.1:8042 ORTHANC_USERNAME=orthanc ORTHANC_PASSWORD=orthanc \
TOTALS_SEGMENTATOR_BACKEND=cli TOTALS_SEGMENTATOR_CLI=TotalSegmentator \
TOTALS_SEGMENTATOR_MODE=fast TOTALS_SEGMENTATOR_TASK=total TOTALS_SEGMENTATOR_TIMEOUT_SEC=1800 && \
/root/ts-venv39/bin/uvicorn main:app --host 0.0.0.0 --port 8005
"@
