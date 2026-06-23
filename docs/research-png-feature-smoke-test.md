# Research PNG Feature Extraction — Smoke Test

验证 Dataset #5（`BENCH-PANCREAS-PNG-MINI`）上 **PNG 路径特征提取** 是否走 `png_basic` extractor（非 `structured_fallback`）。

## 前置

```powershell
.\scripts\start-research-services-local.ps1   # 设置 PLATFORM_ROOT 并启动 8015
.\scripts\restart-backend-8002.ps1
```

`backend/.env` 需包含：

```env
FEATURE_EXTRACTION_SERVICE_URL=http://127.0.0.1:8015
```

feature-service 通过环境变量 `PLATFORM_ROOT`（默认仓库根目录）解析 `data/benchmarks/...` 相对路径。

## 直接测 feature-service

```powershell
$body = @{
  study_instance_uid = "PNG-SEG.pancreas.case_0001"
  payload = @{
    modality = "PNG-2D"
    image_path = "data/benchmarks/pancreas_png_mini/images/case_0001.png"
    mask_path = "data/benchmarks/pancreas_png_mini/masks/case_0001.png"
  }
  options = @{ profile = "png_2d_basic" }
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8015/v1/extract" -ContentType "application/json" -Body $body
```

期望：`extractor` 为 `png_basic` 或 `png_basic+structured_metrics`，`feature_count` ≥ 10。

## 科研端特征实验（Dataset #5）

```powershell
$headers = @{ "X-Research-User"="researcher"; "X-Research-Role"="researcher" }
$body = '{"dataset_id":5,"experiment_type":"feature_extraction","name":"png-feature-round2","input_params":{"profile":"png_2d_basic"}}'
$exp = Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/experiments" -Method POST -Headers $headers -ContentType "application/json" -Body $body
# 轮询 GET /api/research/experiments/{id}
```

期望：

- `status=completed`
- `result.extractor` 含 `png_basic`
- `result.sample_count=20`
- `result.feature_names` 含 `png_roi_mean_intensity`、`png_mask_foreground_pixels` 等

## PNG 特征字段（v1）

| 字段 | 说明 |
|------|------|
| `png_image_width` / `png_image_height` | 图像尺寸 |
| `png_mask_foreground_pixels` | 前景像素数 |
| `png_mask_foreground_ratio` | 前景占比 |
| `png_bbox_width` / `png_bbox_height` | 前景 bbox |
| `png_roi_mean_intensity` / `png_roi_std_intensity` | ROI 强度统计 |
| `png_roi_bg_contrast` | ROI 与背景均值差 |
| `png_connected_components` | 连通域数（降采样近似） |

完整 PyRadiomics 尚未接入 PNG；当前为 **基础 PNG 特征已可用**。

## 常见错误

| 现象 | 原因 | 处理 |
|------|------|------|
| `extractor=structured_fallback` | 未传 `image_path`/`mask_path` | 确认 member `provenance_json` 与后端 `_member_feature_payload` 合并 |
| feature-service 404 | 8015 未启 | `start-research-services-local.ps1` |
| 空 feature matrix | 路径解析失败 | 设置 `PLATFORM_ROOT=F:\00\medical-imaging-platform` 后重启 8015 |
| 实验很慢 | 旧版全图 CC | 已改为降采样 CC；重启 feature-service |

## 第二轮一键验收

```powershell
python scripts/run-png-round2-acceptance.py
```

输出：`data/benchmarks/pancreas_png_mini/round2_acceptance_report.json`
