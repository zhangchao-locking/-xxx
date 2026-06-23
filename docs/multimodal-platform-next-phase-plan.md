# 多模态医学影像 AI 平台 — 下一阶段方案（汇报稿）

> 版本：2026-06-21（双模态闭环 + 产品化收口）  
> 定位：以 **CT** 第一条样板 + **MRI PV** 第二条样板为基线，扩展 **US** 协议；详见 `productization-next-step.md`。  
> 原则：**不推翻**现有临床主链路、OHIF 路由与 `useClinicalWorkbench` 核心流程。

---

## 一、项目新定位

| 维度 | 表述 |
|------|------|
| **产品形态** | 面向医院/科室的 **多模态影像 AI 工作台**：DICOM 入库 → 临床阅片（OHIF）→ AI 任务 → 标注/报告/患者同步 |
| **当前能力** | **CT 容积数据 + TotalSegmentator** 已打通 strict real：平台任务 → 独立 inference-service → 写回 annotation / mask / **DICOM SEG（Orthanc）** |
| **下一阶段** | 在不变更主架构前提下，增加 **模态适配 + 算法注册**，优先 **MRI** 第二条样板；**超声（US）** 做协议与任务模型兼容，算法可后置 |
| **非目标（本轮）** | 不重写工作台；不内嵌模型进 backend；不追求 US 复杂实时分割落地 |

---

## 二、CT 样板链路 — 完成状态与验收证据

### 2.1 已完成的端到端能力

```
临床工作台 / API
  → POST /api/clinical/segmentation/jobs
  → backend segmentation_service + inference_adapter
  → inference-service POST /v1/segment (real, WSL2 CLI)
  → Orthanc 拉 CT → TotalSegmentator → overlay/metrics
  → 可选 EXPORT_DICOM_SEG → highdicom SEG → Orthanc
  → annotation_set / annotation_version / ai_segmentation_result / task.result
  → 前端 loadAnnotations + viewerOverlay(HUD) + reloadViewer(SEG)
```

### 2.2 已确认的验收证据（可写入汇报 PPT）

| 证据项 | 典型结果 |
|--------|----------|
| inference `/health` | `mode=real`, `allow_fallback_to_mock=false` |
| backend `config-snapshot` | `segmentation_fallback_stub=false`, `segmentation_service_url=http://127.0.0.1:8005` |
| 平台 job | `completed`, `metrics.source=totalsegmentator`, `segment_count=88` |
| DICOM SEG | `metrics.dicom_seg_uploaded=true`（如 task #22）；Orthanc 同 Study 下 **Modality=SEG** 新系列 |
| 关键实现 | `inference-service` 独立 HTTP；CT 序列按 slice 数优先并过滤 scout/localizer |

### 2.3 CT 样板已知问题（不阻塞多模态规划）

| 类别 | 说明 | 优先级 |
|------|------|--------|
| **前端标准显示待优化** | OHIF 内 SEG **颜色/图例与参考 CT 自动挂接**未产品化；需手动选 SEG 系列；HUD 为兜底 | P1 显示层 |
| SEG 导出粒度 | 单 SEG 默认 Top-12 器官标签，非 88 器官全量体素归档 | P1 |
| 运行态 | backend/inference 须 strict 单进程启动，避免 stub 旧进程 | 运维 |
| `result.dicom_seg` 对象 | API 层有时仅暴露 `metrics.dicom_seg_uploaded`，完整元数据可统一进 `result_json` | P1 |

---

## 三、多模态平台架构（五层抽象）

在现有 **Scheme A（WSL2 + 独立 inference-service）** 上叠加抽象，**backend clinical API 契约保持不变**，扩展点在 inference 与配置层。

```
┌─────────────────────────────────────────────────────────────────┐
│ 显示层 Display                                                   │
│  OHIF (DICOM SEG / SR 等) │ 工作台 HUD │ 报告 HTML │ 患者端只读   │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│ 统一结果层 Unified Result                                        │
│  Task.result_json │ AnnotationVersion.payload │ AiSegmentationResult │
│  标准字段: overlay, metrics, mask, dicom_seg?, display_hints?    │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│ 统一任务层 Unified Job                                           │
│  clinical: segmentation / (future: classification, detection)    │
│  model_type + options → 异步 task + 轮询                         │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│ 算法注册层 Algorithm Registry                                    │
│  model_type → { modality, engine, endpoint, io_schema, version } │
│  配置: .env + 可选 DB 表 algorithm_registry（P1）                │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│ 模态适配层 Modality Adapter (inference-service 内)               │
│  CT │ MRI │ US — 选序列、预处理、输出编码（SEG/JSON/轮廓）       │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                    Orthanc / DICOM-web / 存储
```

### 3.1 各层职责（与现有代码映射）

| 层 | 职责 | 现有落点 |
|----|------|----------|
| **模态适配** | 按 Modality 选 series、维度、窗宽参考；拒绝非容积序列 | `orthanc_client.py`, `segmentator.py` |
| **算法注册** | `model_type` 解析为引擎与参数 | `SegmentationJobCreate.model_type`, inference `options` |
| **统一任务** | 创建/轮询/失败语义 | `segmentation_service.py`, `clinical.py` |
| **统一结果** | overlay + metrics + 可选 SEG 元数据 | `inference_adapter`, `annotation_service` |
| **显示** | OHIF + 工作台 | `OhifIframeShell`, `ViewerOverlayHud`, SEG 系列 |

### 3.2 扩展原则

1. **新模态 = 新 Adapter + 新 Registry 条目**，不改 `POST /v1/segment` 顶层字段名（`study_instance_uid`, `series_instance_uid`, `model_type`, `options`）。
2. **metrics.source** 标明真实引擎（如 `totalsegmentator`, `nnunet_mri_liver`, `us_stub_v1`）。
3. **显示**：优先 **DICOM 标准对象**（SEG、SR）；JSON overlay 继续服务报告与 HUD。

---

## 四、CT / MRI / US 接入策略

### 4.1 CT（已落地 — 样板）

| 项 | 策略 |
|----|------|
| 数据 | 3D 容积 CT；自动选最大 slice 数 CT，过滤 scout/localizer |
| 算法 | TotalSegmentator（CLI，WSL2）；`model_type`: `default_organ` / `total_organ` |
| 输出 | NIfTI 解析 → segments JSON；可选 **DICOM SEG → Orthanc** |
| 显示 | OHIF 加载 SEG 系列；HUD 图例兜底 |
| 验收 | strict real job + Orthanc SEG +（可选）OHIF 切片叠加 |

### 4.2 MRI（下一条重点模态 — P0 规划 / P1 落地）

| 项 | 策略 |
|----|------|
| 数据 | T1/T2/DWI 等；**必须** SeriesInstanceUID 或规则：优先 3D 容积 / 最大矩阵序列；排除定位像 |
| 算法候选 | 器官/病灶：**nnU-Net** 或科室既有 ONNX（独立进程或第二 inference 端口）；先 1～2 个 `model_type`（如 `mri_brain_tumor`, `mri_liver`） |
| 适配 | `MriAdapter`: 重采样到模型 spacing；强度归一化；与 CT 共用 Orthanc 下载 |
| 输出 | 与 CT 同构：`overlay` + `metrics` + 可选 SEG（同 REFERENCE series） |
| 前端 | **不改**工作台主流程；序列条 + `model_type` 下拉扩展；OHIF 仍 DICOM SEG |
| 风险 | 多序列、4D、增强期相 — `options.phase` / `series_instance_uid` 必填场景需在 UI 明示 |

### 4.3 US（兼容设计 — P2 算法，P1 协议）

| 项 | 策略 |
|----|------|
| 数据 | 2D 帧 / 多帧 US；常为 **单帧或少量帧**，非标准 3D SEG 场景多 |
| 算法 | 首轮：**轮廓/关键点 JSON** 或分类结果，不强制 TotalSegmentator 类 3D 引擎 |
| 适配 | `UsAdapter`: 选 US series；输出 `overlay.type=Contour` 或 SR 友好结构 |
| 显示 | OHIF US 插件能力因版本而异；**P1** 工作台 2D 叠加层（canvas/postMessage 或专用 US viewer）；SEG 仅在有 3D 重建时考虑 |
| 注册 | `model_type=us_xxx` + `metrics.source`；允许 `completed` + 无 SEG（仅 JSON） |

### 4.4 模态对比小结（汇报用表）

| 模态 | 状态 | 典型 AI 输出 | 标准显示 |
|------|------|--------------|----------|
| **CT** | ✅ 样板完成（回归 #29） | 多器官 mask + SEG | OHIF SEG + HUD |
| **MRI** | �� 下一重点 | mask + SEG（Otsu 过渡，见 mri-pv-validation-plan） | OHIF SEG + HUD |
| **US** | �� 协议预留 | 轮廓/分类为主 | 2D 叠加 / SR（后续） |

---

## 五、P0 / P1 / P2 开发计划

### P0 — 必须马上做（4～6 周量级，可并行）

| # | 工作项 | 产出 |
|---|--------|------|
| P0-1 | **固化 CT 运维与验收脚本** | `verify-platform-segmentation.ps1` + 文档「推荐启动顺序」纳入导师包 |
| P0-2 | **算法注册表（配置级）** | `docs/algorithm-registry.yaml` 或 backend 只读配置：`model_type` → modality/engine |
| P0-3 | **MRI 需求冻结** | 1 个目标病种/器官 + 样本 Study 列表 + 选定推理引擎（nnU-Net/ONNX） |
| P0-4 | **MRI Modality Adapter 骨架** | `inference-service/adapters/mri.py` + 选片规则 + mock/real 开关 |
| P0-5 | **统一 result 契约补充** | `task.result` 始终含 `dicom_seg`（若有）与 `display_hints: { preferred_series_modality, seg_series_uid }` |

### P1 — 建议很快做

| # | 工作项 | 产出 |
|---|--------|------|
| P1-1 | **MRI 真实推理第二条样板** | 至少 1 个 `model_type` strict real completed + Orthanc SEG 或等价 |
| P1-2 | **OHIF 显示体验** | 自动提示/跳转 SEG 系列；**SEG 颜色与 segment 标签映射**（记入显示层优化，不阻塞 MRI） |
| P1-3 | SEG 覆盖度 | 提高 `DICOM_SEG_MAX_SEGMENTS` 或分卷 SEG |
| P1-4 | 工作台 `model_type` 按 modality 过滤 | 选 CT study 只显示 CT 模型；MRI 同理 |
| P1-5 | US 任务协议 | `options.frame_index`、2D overlay schema；mock job 走通平台写回 |

### P2 — 后续优化

| # | 工作项 |
|---|--------|
| P2-1 | 患者端 / 科研端只读 SEG 与导出 |
| P2-2 | 多 inference 实例（CT 8005 / MRI 8006）与网关路由 |
| P2-3 | US 实时或视频流推理（若业务需要） |
| P2-4 | 算法版本灰度、A/B metrics 对比 |
| P2-5 | 联邦/脱敏数据集与科研模块深度联动 |

---

## 六、已知问题与后续优化项（含显示）

| ID | 问题 | 归类 | 计划 |
|----|------|------|------|
| DISP-1 | OHIF SEG **颜色渲染**与 segment 标签不一致或未按器官配色 | 前端标准显示待优化 | P1-2 |
| DISP-2 | 需手动切换 SEG 系列 | 显示层 | P1-2 `display_hints` + 工作台提示 |
| SEG-1 | 单 SEG 仅 12 器官 | 导出策略 | P1-3 |
| OPS-1 | reload 多进程导致 stub/fallback 假象 | 运维 | 验收文档强制 config-snapshot |
| API-1 | `result.dicom_seg` 与 metrics 字段不完全一致 | 统一结果层 | P0-5 |
| MRI-1 | 多期相 / 4D 选片 | 模态适配 | P0-3 需求冻结 |

---

## 七、导师汇报 — 建议叙述结构（1 页口头 + 本文件附件）

1. **我们已有什么**：独立推理服务 + 平台 strict real CT 分割 + DICOM SEG 进 Orthanc + 临床工作台闭环。  
2. **我们是什么**：正在从「单点 CT 分割」升级为 **多模态 AI 平台**，五层架构清晰、API 稳定。  
3. **下一步做什么**：**MRI 第二条样板**（P0 设计 + P1 真实验收）；US 只定协议。  
4. **诚实边界**：OHIF 颜色与自动挂 SEG 是 **显示优化项**，不否定 SEG 标准路线已通。  
5. **资源**：继续 WSL2 推理 + Windows 平台；模型按模态增量部署，不重写主系统。

---

## 八、相关文档索引

| 文档 | 用途 |
|------|------|
| `docs/e2e-acceptance-segmentation.md` | CT strict 验收 |
| `docs/ohif-segmentation-display-plan.md` | SEG 显示与 task #22 证据 |
| `docs/wsl2-totalsegmentator-deploy.md` | CT 推理部署 |
| `docs/totalsegmentator-integration-points.md` | 集成边界与 stub 说明 |
| `docs/recommended-startup-strict-real.md` | 运行态收口 |
| `docs/frontend-segmentation-overlay.md` | HUD 与 SEG 双轨 |
| `docs/mri-second-sample-chain-plan.md` | **MRI 第二条样板**（场景、Adapter、注册表、P0～P2） |
| `docs/mri-pv-validation-plan.md` | MRI PV 平台闭环 task #28 |
| `docs/mri-real-model-upgrade-p1.md` | nnU-Net 升级实施包 |
| `docs/us-compatibility-plan.md` | US 协议与 P2 路线 |
| `docs/productization-next-step.md` | 双模态演示与排障 |

---

## 九、下一阶段排期（2026-06-21 更新）

### P0 — 产品化收口（进行中）

| 目标 | 主要工作 | 交付 |
|------|----------|------|
| 可演示 | artifacts 路径、默认 series、display_hints、排障文档 | `productization-next-step.md` |
| 可回归 | CT #29 + MRI #28 命令固化 | `e2e-acceptance-segmentation.md` §4 |

### P1 — MRI 模型升级

| 目标 | 主要工作 | 交付 |
|------|----------|------|
| 真实推理 | `MRI_NNUNET_MODEL_DIR`、MriRunner nnU-Net | `mri-real-model-upgrade-p1.md` |
| 报告 | MRI metrics 进报告模板 | 报告服务扩展 |

### P2 — US 最小落地

| 目标 | 主要工作 | 交付 |
|------|----------|------|
| 协议 | UsAdapter mock、`us_mock_v1` enabled | `us-compatibility-plan.md` |
| 平台 | job completed + 2D overlay/HUD | 验收 US-1～4 |

### P3 — 完整平台闭环

患者端/科研端、模型版本治理、监控运维脚本、结构化报告全模态。

---

**结论**：**CT + MRI 双模态**已在平台层形成闭环（task #29 / #28）；当前阶段以 **产品化演示 + MRI nnU-Net 升级 + US 协议** 为主，OHIF 体验为并行优化项。