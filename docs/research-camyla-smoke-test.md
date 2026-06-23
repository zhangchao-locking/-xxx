# Research Camyla Smoke Test (Round 2)

科研端 **dataset → Camyla auto_research** 真实 runner 联调文档。

## 前置条件

1. Camyla 已安装：`external/camyla/`（347+ 文件）
2. 平台依赖：`.\scripts\setup-camyla-platform.ps1`
3. 数据集 #5 已导入，分割评估结果可选：`eval_predictions_real.json`
4. 三服务运行：backend 8002、literature 8010、paper-agent 8011

详细安装见 `external/camyla/README.platform.md`。

## 环境变量

```powershell
# backend
$env:LITERATURE_SERVICE_URL="http://127.0.0.1:8010"
$env:PAPER_GENERATION_SERVICE_URL="http://127.0.0.1:8011"

# paper-agent（Camyla runner）
$env:PAPER_AGENT_RUNNER="camyla"
$env:LITERATURE_SERVICE_URL="http://127.0.0.1:8010"
$env:JOB_STORE_DIR="..\data\paper-index\jobs"
```

Camyla 数据目录（bridge 会自动设置）：

```powershell
$env:camylanet_raw="F:\00\medical-imaging-platform\data\camylanet\raw"
$env:camylanet_preprocessed="F:\00\medical-imaging-platform\data\camylanet\preprocessed"
$env:camylanet_results="F:\00\medical-imaging-platform\data\camylanet\results"
```

## Preflight 检查

```powershell
$headers = @{ "X-Research-User"="researcher"; "X-Research-Role"="researcher" }
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/camyla/preflight" -Headers $headers
```

Round 2 期望：

- `ready_for_platform_completed: true`
- `platform_launcher: true`
- `camylanet`, `openhands`, `torch`: true
- `recommended_mode: debug_baseline`
- LLM keys 缺失时仍可走 `debug_baseline` 完成路径

## 创建 auto-research 任务

```powershell
$headers = @{
  "X-Research-User"="researcher"
  "X-Research-Role"="researcher"
  "Content-Type"="application/json"
}
$body = '{"dataset_id":5,"research_topic":"Round2 pancreas benchmark","camyla_mode":"debug_baseline"}'
$job = Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/auto-research/jobs" `
  -Method POST -Body $body -Headers $headers
$job.job_id
```

## 轮询状态

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/auto-research/jobs/$($job.job_id)" -Headers $headers
```

状态流转：`pending → running (launching_camyla) → completed`

## 获取结果

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/auto-research/jobs/$($job.job_id)/result" -Headers $headers
```

成功标志：

- `runner_status`: `camyla_completed`
- `run_summary.camyla_return_code`: 0
- `artifacts` 含 `idea.json`, `idea.md`, `platform_result_json`
- `experiment_stages`: export_input → literature_prefetch → camyla_launch 均 completed

## 简化 Camyla 任务 API

```powershell
$body = '{"dataset_id":5,"research_topic":"pancreas PNG benchmark"}'
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/camyla/jobs" -Method POST -Body $body -Headers $headers
```

## Runner 模式说明

| 模式 | 行为 |
|------|------|
| `PAPER_AGENT_RUNNER=camyla` | 真实 subprocess 调用 `platform/launch_platform.py` |
| `PAPER_AGENT_RUNNER=outline` | stub outline runner（fallback） |
| 未安装 Camyla | `runner_status=failed`, 错误码 `camyla_not_installed` |

Platform debug-baseline 路径：

1. 导出 dataset #5 → `data/camyla_jobs/<id>/input/`
2. 预置 baseline（Camyla dataset 905）
3. `--debug-baseline --skip_writeup --skip_review`
4. 退出码 0 + `EXPERIMENT COMPLETED SUCCESSFULLY`

## 错误分类

| 错误码 | 含义 |
|--------|------|
| `camyla_not_installed` | external/camyla 或 launcher 缺失 |
| `camylanet_missing` | CamylaNet 未安装 |
| `openhands_missing` | OpenHands SDK 未安装 |
| `camyla_llm_config_missing` | 完整 LLM 模式缺 API key |
| `camyla_subprocess_failed` | subprocess 非零退出 |

## Round 2 实测记录

- Job ID: `54c54557c1dc46a1`
- 耗时: ~19s（pending → completed）
- Experiment dir: `external/camyla/experiments/2026-06-23_01-24-22_905_attempt_0`
- 完整 JSON: `data/benchmarks/pancreas_png_mini/round2_e2e_camyla_result.json`

## 能力边界

| 能力 | 状态 |
|------|------|
| Platform debug-baseline 完成 | ✅ 真实可用 |
| Idea / outline 生成 | ✅ idea.json + manuscript_outline |
| 完整 LLM writeup | ⚠️ 需 OPENROUTER_API_KEY 等 |
| GPU 训练新模型 | ⚠️ 需完整 CamylaNet 训练链 |
| 文献检索质量 | ⚠️ 依赖 literature-service 查询词 |

## 相关文档

- `docs/camyla-integration-overview.md`
- `docs/camyla-auto-research-smoke-test.md`
- `external/camyla/README.platform.md`
