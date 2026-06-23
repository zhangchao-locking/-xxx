#!/usr/bin/env bash
# Camyla on WSL/Linux — preferred path for full pipeline
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "=== Camyla WSL setup ==="
export camylanet_raw="$ROOT/data/camylanet/raw"
export camylanet_preprocessed="$ROOT/data/camylanet/preprocessed"
export camylanet_results="$ROOT/data/camylanet/results"
export PYTHONUTF8=1
export OPENHANDS_SUPPRESS_BANNER=1
mkdir -p "$camylanet_raw" "$camylanet_preprocessed" "$camylanet_results"

pip install -q "git+https://github.com/yifangao112/CamylaNet.git" || true
pip install -q -r external/camyla/requirements.txt || true
pip install -q --force-reinstall "openhands-sdk==1.17.0" "openhands-tools==1.17.0" || true

python3 external/camyla/platform/seed_baselines.py --dataset-id 905

python3 external/camyla/platform/launch_platform.py \
  --config "$ROOT/external/camyla/platform/config.platform.yaml" \
  --load_ideas "$ROOT/external/camyla/platform/ideas/dataset905_platform.json" \
  --idea_idx 0 --skip_writeup --skip_review --debug-baseline

echo "WSL Camyla smoke completed."
