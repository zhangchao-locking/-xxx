# Strict real 验收态：推荐启动顺序

## 依赖

1. Docker Desktop：`docker compose up -d postgres orthanc ohif`
2. WSL2 `Ubuntu-base` + TotalSegmentator CLI（`/root/ts-venv39/bin/TotalSegmentator`）
3. 科研微服务（8010/8011/8015）：`.\scripts\start-research-services-local.ps1` 或 docker compose
4. 前端（可选）：`cd frontend && npm run dev`

## 顺序

| 顺序 | 环境 | 服务 | 端口 |
|------|------|------|------|
| 1 | Docker | postgres, orthanc, ohif | 5433, 8042, 3003 |
| 2 | Windows/WSL | feature, literature, paper-agent | 8015, 8010, 8011 |
| 3 | WSL | inference-service | 8005 |
| 4 | Windows | FastAPI backend | 8002 |
| 5 | Windows | frontend | 3000 |

## 科研服务（本地快速启动）

```powershell
.\scripts\start-research-services-local.ps1
```

确认 `backend/.env` 已配置 `FEATURE_EXTRACTION_SERVICE_URL`、`LITERATURE_SERVICE_URL`、`PAPER_GENERATION_SERVICE_URL`。

## WSL：inference（strict real）

```powershell
.\scripts\start-inference-wsl.ps1
```

或手动：

```powershell
wsl -d Ubuntu-base bash -lc "cd /mnt/f/00/medical-imaging-platform/inference-service && export INFERENCE_MODE=real ALLOW_FALLBACK_TO_MOCK=false ORTHANC_URL=http://127.0.0.1:8042 ORTHANC_USERNAME=orthanc ORTHANC_PASSWORD=orthanc TOTALS_SEGMENTATOR_BACKEND=cli && /root/ts-venv39/bin/uvicorn main:app --host 0.0.0.0 --port 8005"
```

验收：`Invoke-RestMethod http://127.0.0.1:8005/health` → `allow_fallback_to_mock:false`。

## Windows：backend

```powershell
.\scripts\restart-backend-8002.ps1
```

验收：

```powershell
Invoke-RestMethod http://127.0.0.1:8002/health/ready
Invoke-RestMethod http://127.0.0.1:8002/api/platform/status
```

`segmentation_fallback_stub` 应为 **false**；inference 未启动时 `ready=degraded` 属预期。

## 平台 smoke

```powershell
.\scripts\smoke-test-platform.ps1 -DatasetId 4
```

详见 [platform-smoke-test.md](./platform-smoke-test.md)。

## 科研基准数据

```powershell
python scripts/backfill-study-modalities.py
python scripts/seed-benchmark-dataset.py 4
```

说明见 [research-benchmark-dataset.md](./research-benchmark-dataset.md)。

PNG 2D 分割外部 benchmark（胰腺 mini）见 [pancreas-png-mini-benchmark.md](./pancreas-png-mini-benchmark.md)。

## 常见错误

- **inference 连接失败**：先启 WSL 8005，再看 `/health/ready`
- **TotalSegmentator 找不到**：确认 venv 内 CLI，勿依赖 Windows PATH 下的 wrapper
- **科研服务 fallback**：8010/8011/8015 未启时会走 adapter stub；联调需本地或 docker 启动
- **backend 404 on /health/ready**：旧进程未重启
