# Start Label Studio for research PNG annotation
param(
    [string]$Root = "F:\00\medical-imaging-platform",
    [int]$Port = 8080
)

$ErrorActionPreference = "Stop"
Set-Location $Root

$existing = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "Label Studio port $Port already listening"
    exit 0
}

if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker compose up -d label-studio
    Write-Host "Started label-studio via docker compose on $Port"
    Write-Host "Configure backend/.env:"
    Write-Host "  LABEL_STUDIO_URL=http://127.0.0.1:$Port"
    Write-Host "  LABEL_STUDIO_API_TOKEN=<from LS account settings>"
    Write-Host "  LABEL_STUDIO_PROJECT_ID=<project id>"
    exit 0
}

Write-Host "Docker not found. Install Label Studio manually:" -ForegroundColor Yellow
Write-Host "  pip install label-studio"
Write-Host "  label-studio start --port $Port"
