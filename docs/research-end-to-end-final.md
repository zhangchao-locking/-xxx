# Camyla 科研端端到端验收（最终打通）

## 成功标准（本轮已达成）

- Camyla 本机可运行（camylanet + openhands 已安装）
- Dataset #5 → auto_research → **completed**（`runner_status=camyla_completed`）
- 结构化结果含 plan / run_summary / artifacts / paper_draft / references / logs_tail
- 磁盘资产 `data/camyla_jobs/<platform_job_id>/output/`
- API `/result` + `/assets` + 前端一致
- 标注入口（Label Studio 桥接）+ provenance 回流
- 详见 [platform-final-acceptance-report.md](./platform-final-acceptance-report.md)

## 一键环境准备

```powershell
cd F:\00\medical-imaging-platform
.\scripts\start-platform-all.ps1
# 或分步
.\scripts\setup-camyla-platform.ps1
.\scripts\start-research-services-local.ps1
.\scripts\start-annotation-service.ps1
```

安装内容：

| 包 | 来源 | 用途 |
|----|------|------|
| camylanet | `pip install git+https://github.com/yifangao112/CamylaNet.git` | nnU-Net 框架 |
| openhands-sdk/tools 1.17.0 | PyPI（成对安装） | Camyla 代码生成 |
| 预置 baseline | `platform/seed_baselines.py` | Dataset905 跳过训练 |

**注意**：OpenHands 可能升级 `starlette` 导致 FastAPI 无法启动。若 paper-agent 8011 起不来：

```powershell
pip install "starlette==0.41.3"
```

**WSL 优先**（推荐完整 Camyla 子进程）：

```bash
bash scripts/setup-camyla-wsl.sh
```

Windows 路径映射：`F:\00\medical-imaging-platform` ↔ `/mnt/f/00/medical-imaging-platform`

## Camyla 模式

| 模式 | 说明 |
|------|------|
| `debug_baseline` | 默认；预置 baseline + skip writeup |
| `baseline_only` | 同 debug，无文献 |
| `with_literature` | 含文献检索，仍 skip 全量 writeup |
| `full` | 配置入口；完整流水线需 LLM/GPU |

前端自动科研页可选择；API `camyla_mode` 字段；`GET /api/research/camyla/preflight` 检测环境。

## 启动服务

```powershell
.\scripts\restart-backend-8002.ps1
cd frontend && npm run dev
```

## API 验收（dataset #5）

```powershell
.\scripts\smoke-camyla-auto-research.ps1 -DatasetId 5
```

或手动：

```powershell
$body = @{ dataset_id = 5; research_topic = "Pancreas PNG benchmark"; camyla_mode = "debug_baseline" } | ConvertTo-Json
# POST /api/research/auto-research/jobs → poll → /result → /assets
```

## 前端验收

1. 科研端 → **自动科研** → 选 Dataset #5 → 启动
2. 科研端 → **数据集详情** → **进入标注 (Label Studio)**
3. completed 后查看 plan、references、artifacts、磁盘资产路径

## 平台 Camyla 启动路径

- 启动器：`external/camyla/platform/launch_platform.py`
- 配置：`external/camyla/platform/config.platform.yaml`
- 预置 proposals：`external/camyla/platform/proposals/platform_proposals.json`
- 数据目录：`data/camylanet/{raw,preprocessed,results}`
- Job 目录：`data/camyla_jobs/<platform_job_id>/{input,output,logs}/`

## 标注集成

见 [annotation-integration.md](./annotation-integration.md)

## 临床 smoke

见 [clinical-smoke-test.md](./clinical-smoke-test.md)

```powershell
.\scripts\smoke-test-platform.ps1 -DatasetId 5
```

## 仍依赖外部环境（完整 Camyla 论文级流水线）

- OPENROUTER / DashScope 等 LLM API（完整 writeup、OpenHands 实码生成）
- GPU 全量 nnU-Net 训练（当前为 pre-seed baseline + debug-baseline）
- Label Studio token/project（外链工作区）
