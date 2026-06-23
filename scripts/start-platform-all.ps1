# One-click platform bootstrap (research + annotation + Camyla preflight)
param(
    [string]$Root = "F:\00\medical-imaging-platform"
)

$ErrorActionPreference = "Continue"
Set-Location $Root

Write-Host "=== Platform bootstrap ===" -ForegroundColor Cyan

& "$Root\scripts\setup-camyla-platform.ps1"
& "$Root\scripts\start-research-services-local.ps1"
& "$Root\scripts\start-annotation-service.ps1"

Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. backend: .\scripts\restart-backend-8002.ps1"
Write-Host "2. frontend: cd frontend && npm run dev"
Write-Host "3. smoke: .\scripts\smoke-camyla-auto-research.ps1 -DatasetId 5"
Write-Host "4. clinical: .\scripts\smoke-test-platform.ps1"
