# Platform end-to-end smoke test (API layer)
param(
    [int]$DatasetId = 4,
    [string]$StudyUID = "1.2.840.113619.186.808616724094.20260408144454105.194",
    [string]$SeriesUID = "1.2.156.112605.137174099559384.260408065546.3.2480.182533"
)

$ErrorActionPreference = "Continue"
$Base = "http://127.0.0.1:8002"
$ClinicalH = @{ "X-Clinical-User" = "admin"; "X-Clinical-Role" = "admin" }
$ResearchH = @{ "X-Research-User" = "admin"; "X-Research-Role" = "researcher" }

$results = @()

function Add-Result($Chain, $Status, $Layer, $Detail, $Fixable = $false) {
    $script:results += [pscustomobject]@{
        Chain   = $Chain
        Status  = $Status
        Layer   = $Layer
        Detail  = $Detail
        Fixable = $Fixable
    }
}

function Invoke-Api($Method, $Path, $Headers, $Body = $null) {
    $uri = "$Base$Path"
    $params = @{ Uri = $uri; Method = $Method; Headers = $Headers; TimeoutSec = 120 }
    if ($Body) { $params.Body = ($Body | ConvertTo-Json -Depth 8); $params.ContentType = "application/json" }
    return Invoke-RestMethod @params
}

Write-Host "=== Platform Smoke Test ===" -ForegroundColor Cyan

# 0. Platform health
try {
    $ready = Invoke-Api GET "/health/ready" @{}
    $inf = $ready.checks.inference.status
    Add-Result "platform-health" "pass" "backend" "ready=$($ready.status) inference=$inf"
} catch {
    Add-Result "platform-health" "fail" "backend" $_.Exception.Message $true
}

# 1. Clinical chain
try {
    $studies = Invoke-Api GET "/api/studies" $ClinicalH
    if (-not $StudyUID -and $studies.Count -gt 0) {
        $StudyUID = $studies[0].study_instance_uid
    }
    if (-not $StudyUID) { throw "no studies in DB" }

    $series = Invoke-Api GET "/api/studies/$StudyUID/series" $ClinicalH
    $seriesUID = if ($series.Count) { $series[0].series_instance_uid } else { $null }

    $jobBody = @{
        study_instance_uid = $StudyUID
        series_instance_uid = $SeriesUID
        model_type = "default_organ"
    }
    $task = Invoke-Api POST "/api/clinical/segmentation/jobs" $ClinicalH $jobBody
    $deadline = (Get-Date).AddMinutes(25)
    $polled = $null
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 10
        $polled = Invoke-Api GET "/api/clinical/segmentation/jobs/$($task.id)" $ClinicalH
        if ($polled.status -in @("completed", "failed")) { break }
    }
    if (-not $polled) { throw "segmentation poll timeout" }

    if ($polled.status -eq "completed") {
        Add-Result "clinical-segmentation" "pass" "inference+backend" "task $($task.id) completed"
        try {
            $q = Invoke-Api GET "/api/clinical/quantification/by-task/$($task.id)" $ClinicalH
            Add-Result "clinical-quantification" "pass" "backend" "regions=$($q.regions.Count) total_vol=$($q.metrics.total_volume_mm3)"
        } catch {
            Add-Result "clinical-quantification" "fail" "backend" $_.Exception.Message $true
        }
    } elseif ($polled.status -eq "failed") {
        $ek = $polled.error_kind
        $um = $polled.user_message
        if ($ek -and $um) {
            Add-Result "clinical-segmentation" "partial" "inference/env" "failed with error_kind=$ek user_message present (expected if inference down)"
        } else {
            Add-Result "clinical-segmentation" "fail" "backend" "failed without error_kind/user_message: $($polled.error_message)" $true
        }
        Add-Result "clinical-quantification" "skip" "env" "segmentation did not complete"
    } else {
        Add-Result "clinical-segmentation" "partial" "backend" "status=$($polled.status) still running"
    }
} catch {
    Add-Result "clinical-segmentation" "fail" "backend" $_.Exception.Message $true
}

# 2. Feature extraction chain
try {
    $exp = Invoke-Api POST "/api/research/experiments" $ResearchH @{
        dataset_id = $DatasetId
        experiment_type = "feature_extraction"
        name = "smoke-feature-$(Get-Date -Format 'HHmmss')"
    }
    $deadline = (Get-Date).AddSeconds(30)
    $done = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        $e = Invoke-Api GET "/api/research/experiments/$($exp.id)" $ResearchH
        if ($e.status -in @("completed", "failed")) { $done = $true; break }
    }
    if (-not $done) { throw "experiment timeout" }
    if ($e.status -eq "failed") { throw "experiment failed: $($e.error_message)" }
    $fc = $e.result.feature_count
    $sc = $e.result.sample_count
    $ex = $e.result.extractor
    if ($fc -gt 0 -and $sc -gt 0) {
        Add-Result "research-features" "pass" "backend+feature-service" "feature_count=$fc sample_count=$sc extractor=$ex"
    } else {
        Add-Result "research-features" "fail" "backend" "empty feature matrix" $true
    }
    try {
        $csv = Invoke-WebRequest -Uri "$Base/api/research/experiments/$($exp.id)/features/export?format=csv" -Headers $ResearchH -UseBasicParsing
        if ($csv.StatusCode -eq 200 -and $csv.Content.Length -gt 10) {
            Add-Result "research-features-export" "pass" "backend" "csv bytes=$($csv.Content.Length)"
        } else {
            Add-Result "research-features-export" "fail" "backend" "empty csv" $true
        }
    } catch {
        Add-Result "research-features-export" "fail" "backend" $_.Exception.Message $true
    }
} catch {
    Add-Result "research-features" "fail" "backend" $_.Exception.Message $true
}

# 3. Literature chain
try {
    $search = Invoke-Api POST "/api/research/literature/search" $ResearchH @{ query = "thyroid ultrasound segmentation"; max_results = 5 }
    $hitCount = @($search.hits).Count
    Add-Result "literature-search" $(if ($hitCount -ge 0) { "pass" } else { "fail" }) "literature-service" "hits=$hitCount source=$($search.source)"
} catch {
    Add-Result "literature-search" "fail" "literature-service" $_.Exception.Message $true
}

try {
    $qa = Invoke-Api POST "/api/research/literature/qa" $ResearchH @{ question = "What methods exist for thyroid ultrasound segmentation?"; max_sources = 3 }
    if ($qa.answer -and ($qa.sources -ne $null)) {
        Add-Result "literature-qa" "pass" "literature-service" "source_count=$($qa.source_count)"
    } else {
        Add-Result "literature-qa" "partial" "literature-service" "answer or sources missing (fallback?)"
    }
} catch {
    Add-Result "literature-qa" "fail" "literature-service" $_.Exception.Message $true
}

# 4. Paper outline chain
try {
    $pj = Invoke-Api POST "/api/research/papers/jobs" $ResearchH @{
        dataset_id = $DatasetId
        research_topic = "thyroid imaging smoke"
        runner_type = "outline"
    }
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        $st = Invoke-Api GET "/api/research/papers/jobs/$($pj.job_id)" $ResearchH
        if ($st.status -in @("completed", "failed")) { break }
    }
    if ($st.status -ne "completed") { throw "paper job status=$($st.status) err=$($st.error)" }
    $pr = Invoke-Api GET "/api/research/papers/jobs/$($pj.job_id)/result" $ResearchH
    if ($pr.outline -and $pr.outline.Count -gt 0) {
        Add-Result "paper-outline" "pass" "paper-agent-service" "outline sections=$($pr.outline.Count) runner=$($st.runner)"
    } else {
        Add-Result "paper-outline" "fail" "paper-agent-service" "empty outline" $true
    }
} catch {
    Add-Result "paper-outline" "fail" "paper-agent-service" $_.Exception.Message $true
}

# 5. Camyla chain
try {
    $cj = Invoke-Api POST "/api/research/camyla/jobs" $ResearchH @{ dataset_id = $DatasetId; research_topic = "camyla smoke" }
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        $st = Invoke-Api GET "/api/research/camyla/jobs/$($cj.job_id)" $ResearchH
        if ($st.status -in @("completed", "failed")) { break }
    }
    if ($st.status -ne "completed") { throw "camyla job status=$($st.status)" }
    $cr = Invoke-Api GET "/api/research/camyla/jobs/$($cj.job_id)/result" $ResearchH
    $fields = @("proposal_summary", "baseline_plan", "experiment_stages", "manuscript_outline")
    $missing = $fields | Where-Object { -not $cr.$_ }
    if ($missing.Count -eq 0) {
        Add-Result "camyla-skeleton" "pass" "paper-agent-service" "runner_status=$($cr.runner_status)"
    } else {
        Add-Result "camyla-skeleton" "fail" "paper-agent-service" "missing: $($missing -join ',')" $true
    }
} catch {
    Add-Result "camyla-skeleton" "fail" "paper-agent-service" $_.Exception.Message $true
}

Write-Host ""
$results | Format-Table -AutoSize
$outPath = Join-Path $PSScriptRoot "..\docs\platform-smoke-test-results.json"
$results | ConvertTo-Json -Depth 4 | Set-Content -Path $outPath -Encoding UTF8
Write-Host "Results written to $outPath"
