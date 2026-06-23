# CT + MRI dual-modality smoke (API level). Requires 8002 + 8005 up.
param(
  [string]$CtStudy = "1.2.840.113619.186.808616724094.20260406135426958.249",
  [string]$MriStudy = "1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081",
  [string]$MriSeries = "1.2.826.0.1.3680043.8.498.12145285431841230895080475872412871765"
)
$h = @{ "X-Clinical-User" = "demo"; "X-Clinical-Role" = "radiologist" }
Write-Host "=== health ==="
Invoke-RestMethod http://127.0.0.1:8002/health | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8005/health | ConvertTo-Json
Write-Host "=== MRI active-bundle ==="
Invoke-RestMethod "http://127.0.0.1:8002/api/clinical/annotations/active-bundle?studyUID=$MriStudy&seriesUID=$MriSeries" -Headers $h | ConvertTo-Json -Depth 4
Write-Host "=== artifacts (CT #29 / MRI #28) ==="
foreach ($id in @("29", "28")) {
  try {
    $r = Invoke-WebRequest "http://127.0.0.1:8002/api/clinical/artifacts/masks/$id.json" -Headers $h
    Write-Host "masks/$id.json : $($r.StatusCode)"
  } catch { Write-Host "masks/$id.json : FAIL $($_.Exception.Message)" }
}
Write-Host "=== CT active-bundle (no series filter) ==="
Invoke-RestMethod "http://127.0.0.1:8002/api/clinical/annotations/active-bundle?studyUID=$CtStudy" -Headers $h | Select-Object schema, study_instance_uid | ConvertTo-Json
Write-Host "Done. Full CT job: POST segmentation/jobs total_organ on CtStudy."