# 临床端最小 Smoke Test

## 目标

验证临床主链路：**病例 → AI 分割 → 量化 → 报告**，失败时返回可诊断错误。

## 前置

```powershell
# 基础栈（Orthanc + inference mock）
docker compose up -d postgres orthanc ohif inference

# 或 WSL 真实推理
.\scripts\start-inference-wsl-background.ps1

.\scripts\restart-backend-8002.ps1
```

`backend/.env` 示例：

```env
SEGMENTATION_SERVICE_URL=http://127.0.0.1:8005
SEGMENTATION_FALLBACK_STUB=true
INFERENCE_MODE=mock
```

## 一键脚本

```powershell
.\scripts\smoke-test-platform.ps1
```

## 手动验证

### 1. 平台健康

```http
GET http://127.0.0.1:8002/health/ready
```

关注 `checks.inference.status`：`ok` | `degraded` | `unreachable`

### 2. AI 分割

```http
POST /api/clinical/segmentation/jobs
X-Clinical-User: admin
X-Clinical-Role: admin

{
  "study_instance_uid": "<study>",
  "series_instance_uid": "<series>",
  "model_type": "default_organ"
}
```

轮询 `GET /api/clinical/segmentation/jobs/{id}` 至 `completed` 或 `failed`。

### 3. 失败分类

| runner_status / error | 含义 | 处理 |
|----------------------|------|------|
| `inference_unreachable` | 8005 未启动 | `docker compose up inference` |
| `inference_timeout` | 推理超时 | 增大 timeout 或换 mock |
| `cli_not_found` | TotalSegmentator CLI 缺失 | WSL 环境或 `INFERENCE_MODE=mock` |
| `stub_fallback` | 使用 stub 预测 | 设 `SEGMENTATION_FALLBACK_STUB=false` 走真实 |

### 4. 量化与报告

分割完成后：

```http
POST /api/clinical/quantification/run
POST /api/clinical/reports/generate
```

## 验收标准

- 至少一条分割 job 到达终态（completed 或带分类的 failed）
- `/health/ready` 可解释 inference 状态
- 不再是“只能猜原因”的无分类 500
