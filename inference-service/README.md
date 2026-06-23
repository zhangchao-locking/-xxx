# 轻量分割推理 HTTP 服务

与平台 `backend/app/services/inference_adapter.py` 契约一致，**独立进程**，不嵌入平台 backend。

## 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | `status`, `service`, `mode`, `backend`, `allow_fallback_to_mock`, `cli_on_path`, `orthanc_url` |
| POST | `/v1/segment` | 见下方请求/响应 |

### POST `/v1/segment`

**请求 JSON：**

```json
{
  "study_instance_uid": "1.2.3...",
  "series_instance_uid": "1.2.4...",
  "model_type": "default_organ",
  "options": {}
}
```

**响应 JSON（平台必填字段）：**

```json
{
  "mask": { "format": "...", "study_instance_uid": "...", "model_type": "..." },
  "overlay": {
    "type": "Segmentation",
    "schema": "medimg.annotation.v1",
    "segments": [{ "id": 1, "label": "...", "color": [255,0,0,128], "statistics": {} }]
  },
  "metrics": {
    "volume_mm3": 0,
    "max_diameter_mm": 0,
    "model_type": "default_organ",
    "source": "mock|totalsegmentator|stub",
    "segment_count": 1
  }
}
```

`auto` 回退 mock 时：`metrics.source` 为 `mock`，并含 `metrics.fallback_reason`。

## 模式

| `INFERENCE_MODE` | 行为 |
|------------------|------|
| `mock` | 直接返回模拟 `overlay`/`metrics` |
| `real` | Orthanc 拉 DICOM → CLI/docker TotalSegmentator → 解析 NIfTI |
| `auto` | 同 `real`；失败且 `ALLOW_FALLBACK_TO_MOCK=true` 时回退 mock |

## 环境变量（`config.py`）

| 变量 | 说明 |
|------|------|
| `INFERENCE_MODE` | `mock` / `real` / `auto` |
| `ALLOW_FALLBACK_TO_MOCK` | `auto` 是否回退 mock |
| `ORTHANC_URL` / `ORTHANC_USERNAME` / `ORTHANC_PASSWORD` | 拉取 DICOM |
| `TOTALS_SEGMENTATOR_BACKEND` | `cli`（WSL2 推荐）或 `docker` |
| `TOTALS_SEGMENTATOR_CLI` | 默认 `TotalSegmentator` |
| `TOTALS_SEGMENTATOR_MODE` | `fast` 等 |
| `TOTALS_SEGMENTATOR_TASK` | 默认 `total` |
| `TOTALS_SEGMENTATOR_TIMEOUT_SEC` | CLI/docker 超时 |
| `WORK_DIR` | 临时目录根（默认 `/tmp/inference`） |

## 启动

### Windows / 本地 mock（无需 TotalSegmentator）

```powershell
cd inference-service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:INFERENCE_MODE="mock"
uvicorn main:app --host 127.0.0.1 --port 8005
```

```powershell
curl.exe http://127.0.0.1:8005/health
```

### Docker Compose（默认 mock）

项目根 `.env` 中 `INFERENCE_MODE=mock` 时，容器内无 CLI 也可联调。

```powershell
docker compose up -d inference
```

### WSL2 真实推理

见 [../docs/wsl2-totalsegmentator-deploy.md](../docs/wsl2-totalsegmentator-deploy.md)。

## 平台对接

根目录 `.env`：

```env
SEGMENTATION_SERVICE_URL=http://127.0.0.1:8005
SEGMENTATION_FALLBACK_STUB=true   # 开发
```

配置示例：[../docs/env-segmentation.examples.md](../docs/env-segmentation.examples.md)