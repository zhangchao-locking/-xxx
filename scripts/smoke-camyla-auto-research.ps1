# Smoke test: Camyla auto-research (dataset -> job -> result)
param(
    [int] $DatasetId = 5,
    [string] $BackendUrl = "http://127.0.0.1:8002",
    [string] $ResearchUser = "researcher",
    [string] $ResearchPass = "researcher"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

Write-Host "=== Camyla auto-research smoke (dataset #$DatasetId) ===" -ForegroundColor Cyan

# 1. Camyla preflight
$camylaRoot = Join-Path $root "external\camyla"
if (-not (Test-Path (Join-Path $camylaRoot "launch_camyla.py"))) {
    Write-Host "FAIL: external/camyla not found" -ForegroundColor Red
    exit 1
}
Write-Host "Camyla root OK: $camylaRoot"

# 2. Token
$tokenResp = Invoke-RestMethod -Method POST `
    -Uri "$BackendUrl/api/auth/research/token" `
    -ContentType "application/json" `
    -Body (@{ username = $ResearchUser; password = $ResearchPass } | ConvertTo-Json)
$token = $tokenResp.access_token
$headers = @{ Authorization = "Bearer $token" }

# 3. Create job
$body = @{
    dataset_id = $DatasetId
    research_topic = "Camyla smoke test on dataset $DatasetId"
    literature_query = "pancreas segmentation"
    include_literature = $true
} | ConvertTo-Json

Write-Host "Creating auto-research job..."
$job = Invoke-RestMethod -Method POST `
    -Uri "$BackendUrl/api/research/auto-research/jobs" `
    -Headers $headers -ContentType "application/json" -Body $body

$jobId = $job.job_id
Write-Host "Job ID: $jobId status=$($job.status) runner=$($job.runner_status)"

if ($jobId -like "camyla-stub-*") {
    Write-Host "FAIL: stub job (paper-agent unreachable)" -ForegroundColor Red
    Write-Host ($job | ConvertTo-Json -Depth 5)
    exit 1
}

# 4. Poll
$deadline = (Get-Date).AddSeconds(180)
$final = $null
while ((Get-Date) -lt $deadline) {
    $final = Invoke-RestMethod -Uri "$BackendUrl/api/research/auto-research/jobs/$jobId" -Headers $headers
    Write-Host "  poll: status=$($final.status) progress=$($final.progress) runner=$($final.runner_status)"
    if ($final.status -in @("completed", "failed")) { break }
    Start-Sleep -Seconds 3
}

if (-not $final -or $final.status -notin @("completed", "failed")) {
    Write-Host "FAIL: timeout waiting for job" -ForegroundColor Red
    exit 1
}

# 5. Result
try {
    $result = Invoke-RestMethod -Uri "$BackendUrl/api/research/auto-research/jobs/$jobId/result" -Headers $headers
} catch {
  Write-Host "Result endpoint error (may still be OK if failed without persisted result): $_"
  $result = @{ runner_status = $final.runner_status; errors = @(@{ message = $final.error }) }
}

# 5b. Disk assets
try {
    $assets = Invoke-RestMethod -Uri "$BackendUrl/api/research/auto-research/jobs/$jobId/assets" -Headers $headers
    if ($assets.found) {
        Write-Host "Assets: $($assets.output_dir)"
    }
} catch {
    Write-Host "Assets endpoint: $_"
}

Write-Host "=== Result summary ===" -ForegroundColor Cyan
Write-Host "runner_status: $($result.runner_status)"
if ($result.plan) { Write-Host "plan keys: $($result.plan.Keys -join ', ')" }
if ($result.references) { Write-Host "references: $($result.references.Count)" }
if ($result.errors) { Write-Host "errors: $($result.errors | ConvertTo-Json -Compress)" }

if ($final.status -eq "completed" -and $result.runner_status -eq "camyla_completed") {
    Write-Host "PASS: auto_research completed successfully" -ForegroundColor Green
    exit 0
}

$classifiedFail = @("camylanet_missing", "openhands_missing", "camyla_subprocess_failed", "camyla_llm_config_missing", "camyla_not_installed", "paper_agent_unreachable")
if ($final.status -eq "failed" -and ($result.runner_status -in $classifiedFail -or $result.errors)) {
    Write-Host "PARTIAL: classified failure (fix deps and re-run setup-camyla-platform.ps1)" -ForegroundColor Yellow
    exit 1
}

Write-Host "FAIL: unexpected terminal state" -ForegroundColor Red
Write-Host ($result | ConvertTo-Json -Depth 6)
exit 1
