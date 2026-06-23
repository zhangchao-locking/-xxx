# UI 层 API 联调验收脚本（配合页面点击）
# 在 backend + 科研服务 + inference 已启动后运行

param(
    [int]$DatasetId = 4,
    [string]$Base = "http://127.0.0.1:8002"
)

$ErrorActionPreference = "Continue"
$results = @()

function Add-Result($area, $item, $status, $detail) {
    $script:results += [pscustomobject]@{ Area = $area; Item = $item; Status = $status; Detail = $detail }
}

Write-Host "=== Platform health ===" -ForegroundColor Cyan
try {
    $ready = Invoke-RestMethod "$Base/health/ready" -TimeoutSec 10
    Add-Result "platform" "health/ready" $ready.status ($ready | ConvertTo-Json -Compress)
} catch { Add-Result "platform" "health/ready" "FAIL" $_.Exception.Message }

try {
    $st = Invoke-RestMethod "$Base/api/platform/status" -TimeoutSec 10
    Add-Result "platform" "platform/status" "ok" "fallback_stub=$($st.config.segmentation_fallback_stub)"
} catch { Add-Result "platform" "platform/status" "FAIL" $_.Exception.Message }

Write-Host "=== Clinical APIs ===" -ForegroundColor Cyan
$studyUid = "1.2.840.113619.186.808616724094.20260408144454105.194"
$seriesUid = "1.2.156.112605.137174099559384"
try {
    $boot = Invoke-RestMethod "$Base/api/viewer/bootstrap" -TimeoutSec 10
    $hasDs = [bool]($boot.dataSources -and $boot.dataSources.Count -gt 0)
    Add-Result "clinical" "viewer/bootstrap" $(if ($hasDs) { "PASS" } else { "FAIL" }) "dataSources=$($boot.dataSources.Count)"
} catch { Add-Result "clinical" "viewer/bootstrap" "FAIL" $_.Exception.Message }

try {
    $q = Invoke-RestMethod "$Base/api/clinical/quantification/latest?studyUID=$studyUid" -TimeoutSec 10
    $vol = $q.metrics.total_volume_mm3
    $rc = $q.metrics.region_count
    Add-Result "clinical" "quantification/latest" "PASS" "volume=$vol regions=$rc"
} catch { Add-Result "clinical" "quantification/latest" "FAIL" $_.Exception.Message }

Write-Host "=== Research dataset $DatasetId ===" -ForegroundColor Cyan
try {
    $members = Invoke-RestMethod "$Base/api/research/datasets/$DatasetId/members" -TimeoutSec 15
    Add-Result "research" "dataset members" "PASS" "count=$($members.Count)"
} catch { Add-Result "research" "dataset members" "FAIL" $_.Exception.Message }

Write-Host "=== Literature ===" -ForegroundColor Cyan
try {
    $lit = Invoke-RestMethod -Method Post -Uri "$Base/api/research/literature/search" -ContentType "application/json" -Body '{"query":"thyroid ultrasound"}' -TimeoutSec 30
    Add-Result "literature" "search" $(if ($lit.hits) { "PASS" } else { "WARN" }) "hits=$($lit.hits.Count)"
} catch { Add-Result "literature" "search" "FAIL" $_.Exception.Message }

try {
    $qa = Invoke-RestMethod -Method Post -Uri "$Base/api/research/literature/qa" -ContentType "application/json" -Body '{"question":"What is radiomics?"}' -TimeoutSec 60
    Add-Result "literature" "qa" $(if ($qa.answer) { "PASS" } else { "WARN" }) "sources=$($qa.sources.Count)"
} catch { Add-Result "literature" "qa" "FAIL" $_.Exception.Message }

Write-Host "`n=== Summary ===" -ForegroundColor Green
$results | Format-Table -AutoSize
$out = Join-Path $PSScriptRoot "..\docs\ui-smoke-api-results.json"
$results | ConvertTo-Json | Set-Content $out -Encoding UTF8
Write-Host "Saved $out"
