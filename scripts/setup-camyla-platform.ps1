# Setup Camyla platform runtime (camylanet + baselines)
param(
    [int] $DatasetId = 905
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

Write-Host "=== Camyla platform setup ===" -ForegroundColor Cyan

Write-Host "Installing CamylaNet..."
pip install "git+https://github.com/yifangao112/CamylaNet.git" 2>&1 | Out-Null

Write-Host "Installing OpenHands SDK (matched pair)..."
pip install --force-reinstall "openhands-sdk==1.17.0" "openhands-tools==1.17.0" 2>&1 | Out-Null

$raw = Join-Path $root "data\camylanet\raw"
$pre = Join-Path $root "data\camylanet\preprocessed"
$res = Join-Path $root "data\camylanet\results"
foreach ($d in @($raw, $pre, $res)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }

$env:camylanet_raw = $raw
$env:camylanet_preprocessed = $pre
$env:camylanet_results = $res
$env:PYTHONUTF8 = "1"

python external/camyla/platform/seed_baselines.py --dataset-id $DatasetId

Write-Host "Verify launch_camyla --help..."
$env:OPENHANDS_SUPPRESS_BANNER = "1"
python external/camyla/launch_camyla.py --help 2>&1 | Select-Object -First 5

Write-Host "Setup complete." -ForegroundColor Green
