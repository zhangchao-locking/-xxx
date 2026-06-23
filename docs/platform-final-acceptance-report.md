# 平台最终打通 — 验收报告（2026-06-23）

## 1. 改了哪些文件

| 文件 | 类型 |
|------|------|
| `backend/app/services/research_annotation_service.py` | 新增 |
| `backend/app/services/camyla_job_assets.py` | 新增 |
| `backend/app/services/camyla_preflight.py` | 新增 |
| `backend/app/api/routes/research.py` | 标注 / preflight / assets 路由 |
| `backend/app/services/camyla_adapter.py` | 模式、资产持久化、assets API |
| `paper-agent-service/app/services/camyla_bridge.py` | `CAMYLA_PLATFORM_MODE` |
| `paper-agent-service/app/schemas/auto_research.py` | `camyla_mode` 字段 |
| `external/camyla/platform/launch_platform.py` | 模式开关 `_apply_platform_mode` |
| `frontend/src/api/researchApi.ts` | 标注 / preflight / assets API |
| `frontend/src/views/research/ResearchDatasetDetailView.vue` | 标注入口与会话列表 |
| `frontend/src/views/research/ResearchAutoResearchView.vue` | 模式、preflight、资产面板 |
| `docker-compose.yml` | Label Studio 服务 |
| `.env.example` | 标注 + Camyla 环境变量 |
| `scripts/start-annotation-service.ps1` | 新增 |
| `scripts/start-platform-all.ps1` | 新增 |
| `scripts/setup-camyla-wsl.sh` | 新增 |
| `scripts/smoke-camyla-auto-research.ps1` | assets 检查 |
| `docs/annotation-integration.md` | 新增 |
| `docs/clinical-smoke-test.md` | 新增 |
| `docs/research-end-to-end-final.md` | 更新 |
| `docs/platform-smoke-test-results.json` | smoke 输出 |

## 2. 每个文件改了什么

- **research_annotation_service**：科研 PNG 样本列举、Label Studio 任务创建、image 资产路由、provenance 回流。
- **camyla_job_assets**：`data/camyla_jobs/<id>/output/` 写入 result / manifests / logs_tail。
- **camyla_preflight**：检测 camylanet、openhands、python、路径、API key，推荐 `debug_baseline` 模式。
- **research.py**：`POST/GET` 标注任务、`import`、preflight、`/assets` 端点。
- **camyla_adapter**：`camyla_mode` 透传；completed 时 `persist_job_assets`；`get_job_assets` 读磁盘。
- **camyla_bridge**：manifest 模式 → `CAMYLA_PLATFORM_MODE` 环境变量与 `--debug-baseline` 逻辑。
- **launch_platform.py**：读取 `CAMYLA_PLATFORM_MODE` 自动附加 CLI flags。
- **前端**：数据集详情「进入标注」；自动科研页模式选择与资产路径展示。
- **docker-compose**：`label-studio` 8080 + volume。
- **脚本**：一键启动研究栈 + 标注 + Camyla WSL smoke。

## 3. 新增了哪些接口 / 服务能力

| 接口 | 说明 |
|------|------|
| `POST /api/research/datasets/{id}/annotation/jobs` | 发起 PNG 标注 |
| `GET /api/research/datasets/{id}/annotation/jobs` | 列出标注会话 |
| `GET /api/research/annotation/jobs/{session_id}` | 查询状态 |
| `POST /api/research/annotation/jobs/{session_id}/import` | 回流 provenance |
| `GET /api/research/annotation/assets/.../image` | LS 加载 PNG |
| `GET /api/research/camyla/preflight` | Camyla 环境检测 |
| `GET /api/research/auto-research/jobs/{id}/assets` | 磁盘资产清单 |

服务能力：科研标注桥接、Camyla 模式切换、job 资产化目录、临床失败 error_kind 分类（既有）。

## 4. 已真实可用的能力

- Dataset #5 → auto_research → **completed**（`runner_status=camyla_completed`）
- 结构化结果：plan / run_summary / artifacts / paper_draft / references / logs_tail
- 磁盘资产：`data/camyla_jobs/<platform_job_id>/output/result.json` 等
- API + 前端可读 completed 结果与 assets
- 科研数据集标注：平台内发起会话、查询、import 回流 provenance（LS 未配 token 时为 degraded，会话仍创建）
- 临床：分割 task 46 completed → 量化 78 regions
- 特征提取 png_basic、文献检索、paper outline、Camyla skeleton 全 pass
- 一键脚本：`start-platform-all.ps1`、`smoke-camyla-auto-research.ps1`、`smoke-test-platform.ps1`

## 5. 仍依赖外部环境的能力

| 能力 | 依赖 |
|------|------|
| Label Studio 完整工作区 | `LABEL_STUDIO_URL` + API token + project id；`docker compose up label-studio` |
| Camyla 全量论文 writeup | OPENROUTER / DashScope 等 LLM API |
| Camyla 全量 nnU-Net 训练 | GPU + 非 debug-baseline 模式 |
| 临床真实 TotalSegmentator | WSL inference 8005（当前 smoke 已 ok） |
| Qdrant / GROBID | P1，未接 |

## 6. 本地启动与验证方式

```powershell
cd F:\00\medical-imaging-platform
.\scripts\start-platform-all.ps1
.\scripts\restart-backend-8002.ps1
cd frontend; npm run dev

# 科研 Camyla smoke
.\scripts\smoke-camyla-auto-research.ps1 -DatasetId 5

# 全平台 smoke（含临床）
.\scripts\smoke-test-platform.ps1 -DatasetId 5

# 标注（可选）
.\scripts\start-annotation-service.ps1
# 配置 backend/.env LABEL_STUDIO_* 后前端数据集详情 → 进入标注
```

WSL Camyla 直连：`bash scripts/setup-camyla-wsl.sh`

## 7. 一次完整科研端 auto_research completed 摘要

- **Job ID**：`a4b2cab72ce34bed`（platform_job_id: `e9803d10a3284b97`）
- **输入**：dataset_id=5, BENCH-PANCREAS-PNG-MINI, 20 PNG samples
- **模式**：debug_baseline + pre-seed Dataset905 baseline
- **输出**：status=completed, runner_status=camyla_completed, references=10
- **资产**：`data/camyla_jobs/e9803d10a3284b97/output/result.json`, artifacts_manifest.json, logs/logs_tail.txt
- **验证**：`GET .../jobs/a4b2cab72ce34bed/result` + `/assets` found=true

## 8. 一次最小标注闭环摘要

- **操作**：`POST /api/research/datasets/5/annotation/jobs` → session_id=2
- **样本**：dataset #5 首个 PNG（external_png_segmentation provenance）
- **LS 状态**：未配置 URL/token 时 `launch_url` 为空、`task_created=false`，平台会话仍落库
- **回流**：`POST .../annotation/jobs/2/import` → status=imported, export_path=`data/annotation_exports/session_2/import_payload.json`，member provenance 更新
- **配置 LS 后**：`launch_url` 指向 LS 项目页，可真实标注

## 9. 一次最小临床链路摘要

- **健康**：`/health/ready` inference=ok, mode=real, TotalSegmentator CLI resolved
- **分割**：task 46 completed（study/series 来自 Orthanc）
- **量化**：78 regions, total_volume_mm3≈6.62e6
- **失败诊断**：segmentation job 带 `error_kind` / `user_message`（inference 不可用时 partial 而非裸 500）

## 10. 当前阻塞点

1. Label Studio 需用户自行配置 API token 与 project id 才能获得外链工作区（服务可用 docker 启动）
2. OpenHands 安装可能升级 starlette — paper-agent 8011 需 `pip install starlette==0.41.3` 修复
3. Camyla `full` 模式未在本轮实测（仅配置入口）
4. 标注 brush mask 精细解码仍为 P1

## 11. 下一步建议（P1）

1. 配置 Label Studio 并完成 dataset #5 真实标注 E2E
2. PyRadiomics PNG/NIfTI 扩展（保留 png_basic fallback）
3. Qdrant + GROBID 文献增强
4. WSL 验证通过后补 Camyla Dockerfile/Compose
5. 更强 2D 分割模型 + negative 样本路径

---

### 今晚完成 vs fallback

| 项 | 状态 |
|----|------|
| auto_research completed | ✅ 真实 |
| 资产化目录 | ✅ 真实 |
| 标注平台入口 + provenance 回流 | ✅ 真实（LS 外链需配置） |
| 临床分割链路 | ✅ 真实 completed |
| Camyla full / LLM writeup | ⏸ 配置入口 only |
| Qdrant/GROBID | ❌ P1 |
