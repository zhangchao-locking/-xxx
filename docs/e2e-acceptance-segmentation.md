# 端到端验收：分割（含 strict real）

## 0. Strict real 前置（必做）

验收前**不要**假设 `.env` 文件即运行态。必须先查：

```powershell
curl.exe -s http://127.0.0.1:8002/health
curl.exe -s -H "X-Research-User: admin" -H "X-Research-Role: admin" http://127.0.0.1:8002/api/platform/config-snapshot
curl.exe -s http://127.0.0.1:8005/health
```

| 检查项 | 期望（strict real） |
|--------|---------------------|
| `config-snapshot.segmentation_service_url` | `http://127.0.0.1:8005` |
| `config-snapshot.segmentation_fallback_stub` | **false** |
| inference `mode` | **real** |
| inference `allow_fallback_to_mock` | **false** |

若 snapshot 仍为 `segmentation_fallback_stub=true`：说明 **8002 上是旧 backend 进程**（常见 `--reload` 多 PID）。停干净后**单进程**重启，**不要** `--reload`。

### 结果判定

| 现象 | 含义 |
|------|------|
| `completed` + `metrics.source=totalsegmentator` | 平台 strict real 成功 |
| `completed` + `metrics.source=stub` | backend 仍在 silent stub（配置或旧进程） |
| `failed` + `error_message` | strict 生效，inference/Orthanc 等需排查（**正确失败**） |

## 1. 健康检查

| 步骤 | 命令 | 期望 |
|------|------|------|
| 推理服务 | `curl http://127.0.0.1:8005/health` | `status: ok`, `mode: real`（验收态） |
| 平台后端 | `curl http://127.0.0.1:8002/health` | `{"status":"ok"}` |
| 配置快照 | `GET /api/platform/config-snapshot` | `segmentation_fallback_stub: false` |
| Orthanc | `http://127.0.0.1:8042` | 可登录 |

## 2. 平台级 smoke（推荐）

```powershell
F:\00\medical-imaging-platform\scripts\verify-platform-segmentation.ps1 `
  -StudyInstanceUID "1.2.840.113619.186.808616724094.20260406135426958.249"
```

或手动：`POST /api/clinical/segmentation/jobs` → 轮询 `GET .../jobs/{id}` → `GET .../result`。

## 3. 直连 inference（可选，非平台验收）

```powershell
curl.exe -X POST http://127.0.0.1:8005/v1/segment -H "Content-Type: application/json" -d "{...}"
```

## 4. 前端工作台（可选）

`http://127.0.0.1:3000/clinical/workbench?studyUID=...` → AI 分割 → 轮询 → 标注刷新。

### 4.1 CT 回归（MRI 改动后，2026-06-21）

| 项 | task #29 |
|----|----------|
| study | `1.2.840.113619.186.808616724094.20260406135426958.249` |
| model | `total_organ` |
| status | **completed** |
| `metrics.source` | **totalsegmentator** |
| `segment_count` | 88 |
| `dicom_seg_uploaded` | true |
| `modality` | CT |
| annotation | set **3**, version **26** |
| mask | `storage/masks/29.json` |
| active-bundle | ✅ 88 segments |

**结论**：MRI registry/adapter 改动 **未破坏** CT 平台链路。

### 4.2 MRI 工作台 API 验证（与前端同契约）

Study: `1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081`  
Series: `1.2.826.0.1.3680043.8.498.12145285431841230895080475872412871765`

```text
GET /api/clinical/annotations/active-bundle?studyUID=...&seriesUID=...
```

| 项 | 结果 |
|----|------|
| set / version | **5** / **25** |
| payload | `flair_hyperintensity`, `medimg.annotation.v1` |
| metrics | `modality=MR`, `source=mri_pv_otsu_processing` |
| 前端 HUD | `useClinicalWorkbench` → `viewerOverlay` ← `overlayFromAnnotationPayload` |

工作台 URL：

`http://127.0.0.1:3000/clinical/workbench?studyUID=1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081`

**须选中 FLAIR MR 系列**（`seriesUID` 与 job #28 一致），否则 active-bundle 可能无 series 过滤命中。

Orthanc：该 study 下 **3** 个 series（含 MR + SEG）。OHIF 颜色/自动 SEG 为体验项，不阻塞「平台可见」。

## 5. 推荐启动顺序

见 [recommended-startup-strict-real.md](./recommended-startup-strict-real.md)。

## 6. 验收记录

| 日期 | INFERENCE_MODE | backend fallback_stub（快照） | task_id | metrics.source | segment_count | 备注 |
|------|----------------|------------------------------|---------|----------------|---------------|------|
| 2026-06-20 | real | false | 11 | totalsegmentator | 88 | strict 收口后平台 job 成功 |