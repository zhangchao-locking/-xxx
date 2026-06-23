# Camyla 自动科研集成总览

## 目标

将 Camyla 从「论文 runner 分支」升级为科研端 **全自动科研主引擎**：

`数据集输入 → 自动实验计划 → Camyla 执行 → 自动汇总 → 论文草稿 / 结构化产出`

## 架构

```mermaid
flowchart LR
  FE[科研前端 Auto Research] --> BE[backend 8002]
  BE --> Export[camyla_export_service]
  Export --> Input[data/camyla_jobs/job_id/input]
  BE --> Lit[literature-service 8010]
  BE --> PA[paper-agent-service 8011]
  PA --> Camyla[external/camyla launch_camyla.py]
  PA --> JobStore[data/paper-index/jobs]
```

## 组件职责

| 组件 | 职责 |
|------|------|
| `backend` | 数据集导出、文献预检索、创建 auto-research job、代理状态/结果 |
| `paper-agent-service` | 任务队列、`run_camyla_job`、结构化 `AutoResearchResult` |
| `literature-service` | 文献检索，注入 Camyla 上下文 |
| `external/camyla` | 自动分析、编排、实验（subprocess） |
| `frontend` | `/research/auto-research` 主入口 |

## API

### Backend

- `POST /api/research/auto-research/jobs` — 创建任务（导出 dataset + 文献 + 转发 paper-agent）
- `GET /api/research/auto-research/jobs/{job_id}` — 轮询状态
- `GET /api/research/auto-research/jobs/{job_id}/result` — 结构化结果

Body 示例：

```json
{
  "dataset_id": 5,
  "research_topic": "胰腺 PNG 分割 benchmark",
  "literature_query": "pancreas segmentation CT",
  "include_literature": true
}
```

### Paper-agent

- `POST /v1/auto-research-jobs`
- `GET /v1/auto-research-jobs/{job_id}`
- `GET /v1/auto-research-jobs/{job_id}/result`

## 任务状态

`pending → preparing → running → summarizing → completed | failed`

`runner_status` 示例：`preflight`, `literature_prefetch`, `launching_camyla`, `camylanet_missing`, `camyla_invoked`

## 结果结构 (`medimg.research.camyla.result.v2`)

- `plan` — 研究主题、数据集、假设
- `run_summary` — work_dir、Camyla 退出码
- `artifacts` — idea JSON、config、input manifest
- `paper_draft` — outline + related work
- `references` — 预检索文献
- `errors` — 分类错误码
- `logs_tail` — 子进程日志尾部

## 环境变量

| 变量 | 服务 | 说明 |
|------|------|------|
| `PAPER_GENERATION_SERVICE_URL` | backend | 默认 `http://127.0.0.1:8011` |
| `LITERATURE_SERVICE_URL` | backend / paper-agent | 默认 `http://127.0.0.1:8010` |
| `CAMYLA_ROOT` | paper-agent | 默认 `../external/camyla` |
| `OPENROUTER_API_KEY` 等 | Camyla `config.yaml` | 完整 writeup 需要；smoke 可 skip |

## 数据路径

- 输入：`data/camyla_jobs/<platform_job_id>/input/`
- 任务：`data/paper-index/jobs/<job_id>.json`
- Camyla 运行：`data/paper-index/jobs/camyla_runs/<job_id>/`

## 相关文件

- `backend/app/services/camyla_export_service.py`
- `backend/app/services/camyla_adapter.py`
- `paper-agent-service/app/runners/camyla_runner.py`
- `paper-agent-service/app/services/camyla_bridge.py`
- `frontend/src/views/research/ResearchAutoResearchView.vue`
- `external/camyla/README.platform.md`
