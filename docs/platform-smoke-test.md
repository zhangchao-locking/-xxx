# Platform smoke test guide

Run automated API smoke test:

```powershell
cd F:\00\medical-imaging-platform
.\scripts\start-research-services-local.ps1   # if 8010/8011/8015 not up
.\scripts\restart-backend-8002.ps1
# WSL inference (clinical full pass):
.\scripts\start-inference-wsl.ps1
.\scripts\smoke-test-platform.ps1 -DatasetId 4
```

Results are written to `docs/platform-smoke-test-results.json`.

UI 层 API 预检（配合页面点击验收）：

```powershell
.\scripts\ui-smoke-api.ps1 -DatasetId 4
```

结果写入 `docs/ui-smoke-api-results.json`。前端 dev：`cd frontend && npm run dev` → `http://127.0.0.1:3000`。

## Five chains

| Chain | What it validates | Pass criteria |
|-------|-------------------|---------------|
| Clinical | segmentation + quantification | completed task + quant OR failed with `error_kind` + `user_message` |
| Features | feature-service + export | `feature_count>0`, CSV download |
| Literature | search + Q&A | hits returned, Q&A has `sources[]` |
| Paper | outline runner | job completed, outline sections |
| Camyla | skeleton runner | four JSON fields present |

## Health probes

| Service | URL |
|---------|-----|
| Backend liveness | `http://127.0.0.1:8002/health` |
| Backend readiness | `http://127.0.0.1:8002/health/ready` |
| Platform status (UI) | `http://127.0.0.1:8002/api/platform/status` |
| Inference | `http://127.0.0.1:8005/health` |
| Feature | `http://127.0.0.1:8015/v1/health` |
| Literature | `http://127.0.0.1:8010/v1/health` |
| Paper agent | `http://127.0.0.1:8011/v1/health` |

## Common failures

| Symptom | Layer | Fix |
|---------|-------|-----|
| `/health/ready` 404 | backend stale process | `.\scripts\restart-backend-8002.ps1` |
| inference `service_unavailable` | env | start WSL inference on 8005 |
| literature stub / empty hits | config | set `LITERATURE_SERVICE_URL`, start 8010 |
| feature `structured_fallback` only | config | start 8015 or accept fallback |
| ML `need at least 4 samples` | data | add more dataset members or use demo multi-sample dataset |

## Frontend manual checks

- Clinical workbench → AI 分割 → 量化分析 panel
- Research → 实验 → 特征提取 / ML / 论文 / Camyla
- Research → 文献 → 检索 + 带引用问答
