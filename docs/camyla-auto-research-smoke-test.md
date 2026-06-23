# Camyla 自动科研 Smoke Test

最小验收路径：**dataset #5 → auto_research job → running → completed/failed（带分类错误）**

## 前置条件

1. Camyla 已 clone 到 `external/camyla`（见 `external/camyla/README.platform.md`）
2. 数据集 #5 (`BENCH-PANCREAS-PNG-MINI`) 已导入
3. 服务已启动（可用 `scripts/start-research-services-local.ps1`）

| 服务 | 端口 |
|------|------|
| backend | 8002 |
| literature-service | 8010 |
| paper-agent-service | 8011 |

## 0. 环境准备（必须先执行）

```powershell
cd F:\00\medical-imaging-platform
.\scripts\setup-camyla-platform.ps1
pip install "starlette==0.41.3"   # 若 paper-agent 8011 无法启动
.\scripts\start-research-services-local.ps1
```

## 1. 验证 Camyla 本机可调用

```powershell
cd F:\00\medical-imaging-platform\external\camyla
python launch_camyla.py --help
```

- **成功**：显示 help
- **预期失败（常见）**：`ModuleNotFoundError: camylanet` → 平台应报告 `camylanet_missing`

## 2. 验证数据集导出

```powershell
cd F:\00\medical-imaging-platform
python -c "
from backend.app.db.session import SessionLocal
from backend.app.services.camyla_export_service import export_camyla_input
db = SessionLocal()
meta = export_camyla_input(db, 5, 'smoke-test-job')
print(meta)
"
```

期望：`exported_sample_count > 0`，目录 `data/camyla_jobs/smoke-test-job/input/manifest.json` 存在。

## 3. API 创建 auto-research 任务

获取科研 token 后：

```powershell
$token = "<research-bearer-token>"
$body = @{
  dataset_id = 5
  research_topic = "Pancreas PNG segmentation benchmark smoke test"
  literature_query = "pancreas segmentation"
  include_literature = $true
} | ConvertTo-Json

$job = Invoke-RestMethod -Method POST `
  -Uri "http://127.0.0.1:8002/api/research/auto-research/jobs" `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body $body

$job | ConvertTo-Json
```

记录 `job_id`。

## 4. 轮询状态

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/auto-research/jobs/$job.job_id" `
  -Headers @{ Authorization = "Bearer $token" }
```

状态应经过 `preparing` / `running` / `summarizing`，最终 `completed` 或 `failed`。

## 5. 获取结果

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/auto-research/jobs/$job.job_id/result" `
  -Headers @{ Authorization = "Bearer $token" }
```

### 成功时检查

- `status`: **completed**
- `runner_status`: **camyla_completed**
- `plan` 含 dataset_code、camyla_dataset_id=905、sample_count=20
- `artifacts` 非空（含 experiment_dir / manager.pkl 等）
- `paper_draft.status`: camyla_completed

### 失败时检查（仍算通过 smoke）

- `runner_status` 为明确分类：`camylanet_missing`, `camyla_subprocess_failed`, `paper_agent_unreachable`
- `errors[].code` 与 `logs_tail` 有具体信息
- **不是** stub 假成功（`status: completed` 且无实质 Camyla 调用记录）

## 6. 前端路径

1. 登录科研端 → **自动科研**
2. 选择 dataset #5，填写研究目标，勾选文献注入
3. **一键启动自动科研**
4. 观察阶段与结构化结果面板

或从数据集详情页：**一键自动科研 (Camyla)**

## 一键脚本

```powershell
.\scripts\smoke-camyla-auto-research.ps1 -DatasetId 5
```

## 常见失败原因

| 现象 | 原因 | 处理 |
|------|------|------|
| `paper_agent_unreachable` | paper-agent 未启动或 URL 错误 | 检查 8011、`PAPER_GENERATION_SERVICE_URL` |
| `camylanet_missing` | 未安装 camylanet | 按 Camyla 官方文档安装；或接受分类失败 |
| `camyla_llm_config_missing` | config.yaml 缺 API key | smoke 使用 skip_writeup；或配置 key |
| `exported_sample_count: 0` | dataset 无 PNG provenance 路径 | 重新导入 benchmark #5 |
| 文献为空 | literature-service 未启动 | 启动 8010 或关闭 include_literature |

## 判定成功

本轮 smoke **通过** 当且仅当：

1. 从 dataset #5 成功创建 job
2. 状态可轮询到终态
3. 结果 JSON 包含 `plan`、`run_summary`、`paper_draft` 或 `errors`（分类失败）
4. 无「假 completed」stub 成功
