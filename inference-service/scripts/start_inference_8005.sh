#!/bin/bash
set -e
source /root/ts-venv39/bin/activate
pip install -q PyYAML
pkill -f 'uvicorn main:app.*8005' 2>/dev/null || true
sleep 2
cd /mnt/f/00/medical-imaging-platform/inference-service
export INFERENCE_MODE=real ALLOW_FALLBACK_TO_MOCK=false EXPORT_DICOM_SEG=true
nohup uvicorn main:app --host 0.0.0.0 --port 8005 > /tmp/inference-8005.log 2>&1 &
sleep 5
python3 -c "import httpx; print('health', httpx.get('http://127.0.0.1:8005/health', timeout=10).text)"
python3 -c "import httpx; print('algorithms', httpx.get('http://127.0.0.1:8005/v1/algorithms', timeout=10).text)"