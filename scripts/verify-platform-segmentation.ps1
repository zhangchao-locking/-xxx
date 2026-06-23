# Platform-level segmentation smoke (Windows PowerShell)
# Requires: backend :8002, inference :8005, Orthanc with at least one CT study in DB
param(
  [Parameter(Mandatory = $true)]
  [string]$StudyInstanceUID,
  [string]$SeriesInstanceUID = "",
  [string]$BackendBase = "http://127.0.0.1:8002",
  [string]$InferenceBase = "http://127.0.0.1:8005",
  [int]$PollSec = 15,
  [int]$MaxWaitSec = 1900
)

$ErrorActionPreference = "Stop"
$headers = @{
  "X-Clinical-User" = "demo"
  "X-Clinical-Role" = "radiologist"
  "Content-Type"    = "application/json"
}

Write-Host "=== inference health ===" -ForegroundColor Cyan
$inf = Invoke-RestMethod -Uri "$InferenceBase/health" -Method Get
$inf | ConvertTo-Json -Compress
if ($inf.mode -ne "real") { Write-Warning "INFERENCE mode is $($inf.mode), expected real for strict acceptance" }

Write-Host "=== backend health ===" -ForegroundColor Cyan
try {
  Invoke-RestMethod -Uri "$BackendBase/health" -Method Get | Out-Null
  Write-Host "backend ok"
} catch {
  Write-Warning "backend /health failed: $_"
}

Write-Host "=== create platform segmentation job ===" -ForegroundColor Cyan
$body = @{
  study_instance_uid  = $StudyInstanceUID
  series_instance_uid = if ($SeriesInstanceUID) { $SeriesInstanceUID } else { $null }
  model_type          = "default_organ"
  options             = @{}
} | ConvertTo-Json -Depth 5

$task = Invoke-RestMethod -Uri "$BackendBase/api/clinical/segmentation/jobs" -Method Post -Headers $headers -Body $body
Write-Host "task id=$($task.id) status=$($task.status)"
$taskId = $task.id

$deadline = (Get-Date).AddSeconds($MaxWaitSec)
while ((Get-Date) -lt $deadline) {
  Start-Sleep -Seconds $PollSec
  $t = Invoke-RestMethod -Uri "$BackendBase/api/clinical/segmentation/jobs/$taskId" -Method Get -Headers $headers
  Write-Host "$(Get-Date -Format 'HH:mm:ss') status=$($t.status) progress=$($t.progress)"
  if ($t.status -eq "completed" -or $t.status -eq "failed") { break }
}

if ($t.status -ne "completed") {
  Write-Error "Job did not complete: $($t.status) error=$($t.error_message)"
}

Write-Host "=== task result (platform) ===" -ForegroundColor Cyan
$t.result | ConvertTo-Json -Depth 6

Write-Host "=== ai_segmentation_result row ===" -ForegroundColor Cyan
$res = Invoke-RestMethod -Uri "$BackendBase/api/clinical/segmentation/jobs/$taskId/result" -Method Get -Headers $headers
$metrics = $res.metrics
if ($metrics -is [string]) { $metrics = $metrics | ConvertFrom-Json }
Write-Host "metrics.source=$($metrics.source) segment_count=$($metrics.segment_count)"
if ($metrics.source -ne "totalsegmentator") {
  Write-Error "Expected metrics.source=totalsegmentator, got $($metrics.source)"
}
Write-Host "annotation_version_id=$($res.annotation_version_id) mask=$($res.mask_storage_uri)"
Write-Host "PASS platform real segmentation" -ForegroundColor Green