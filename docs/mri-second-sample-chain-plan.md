# MRI 第二条样板链路 — 实施方案

> 版本：2026-06-21  
> 前提：CT + TotalSegmentator + DICOM SEG 已为第一条可验收样板（见 `multimodal-platform-next-phase-plan.md`）。  
> **本轮目标**：明确 MRI 接入路径、选型、Adapter 与算法注册，并完成**可执行的最小落地准备**；**不要求**本轮 MRI 真实模型已跑通。  
> **无院内 MRI 数据**：见 **`docs/mri-progress-without-hospital-data.md`**（公开 BraTS FLAIR + NIfTI→DICOM 两阶段验收）。

---

## 1. 背景与目标

### 1.1 为什么 MRI 是第二条样板

| 原因 | 说明 |
|------|------|
| 与 CT 差异足够 | 序列语义（T1/T2/FLAIR/DWI）、强度分布、选片规则与 CT 不同，能验证「模态适配层」设计 |
| 与 CT 复用足够 | 同一套 Orthanc、OHIF、clinical job、annotation、inference HTTP、`/v1/segment` 契约、DICOM SEG 显示路线 |
| 产品叙事 | 「多模态 AI 工作台」需第二条**真实模态**样板，US 更适合第三条（2D/协议优先） |
| 风险可控 | 单场景、单主序列 3D 容积即可形成最小闭环，多序列融合可放 P2 |

### 1.2 本轮目标

- 冻结 **1 个** MRI 样板业务场景与 `model_type` 命名  
- 定义 **MRI Adapter** 职责并与现有目录映射  
- 给出 **CT/MRI 算法注册**最小方案（配置驱动，不破坏 CT）  
- P0 代码骨架：`adapters/` + `config/algorithm_registry.yaml`（占位）

### 1.3 本轮不做什么

- 不替换、不重写 TotalSegmentator / CT 主链路  
- 不实现完整 nnU-Net 训练与生产级多期相融合  
- 不展开 US 落地  
- 不解决 OHIF SEG 颜色渲染（属显示层 P1，见 `ohif-segmentation-display-plan.md`）

---

## 2. MRI 样板场景选择

### 2.1 候选清单与对比

| 候选 | 数据可获得性 | 任务/模型成熟度 | 与 CT 平台复用 | 接入难度 | 展示/报告闭环 |
|------|--------------|-----------------|----------------|----------|----------------|
| **A. 脑 MRI — 3D FLAIR 单序列分割** | 高（BraTS/公开 DICOM 易导入 Orthanc） | 高（nnU-Net 系方案多） | 高（3D 容积 → SEG 同 CT） | 中 | 中（体积/病灶计数可进 metrics） |
| B. 肝脏 MRI — T1/T2 单序列 | 中（依赖院内是否有腹部 MRI） | 中 | 高 | 中 | 高（与 CT 肝段报告类似） |
| C. 前列腺 MRI — T2 + ADC 多序列 | 中偏低 | 中（常需双序列） | 中（多序列 Adapter 复杂） | 高 | 中 |
| D. 脊柱 MRI | 中 | 中 | 中（层厚/FOV 差异大） | 中高 | 中 |

### 2.2 最终推荐（冻结）

**推荐场景 A：脑 MRI — 3D FLAIR 容积序列的单序列分割样板**

| 维度 | 理由 |
|------|------|
| 模态辨识度 | 明确是 MRI，与 CT 全器官 TotalSegmentator 形成清晰对比 |
| 最小闭环 | **单序列 3D** 即可推理与 SEG，无需首轮做多序列配准 |
| 数据 | 可先用公开脑 MRI DICOM 导入 Orthanc 做 demo；不依赖当前院内是否已有 MRI |
| 显示 | 与 CT 相同：**DICOM SEG → Orthanc → OHIF 选 SEG 系列** |
| 扩展 | P2 再增加 T1+FLAIR 融合、BraTS 多标签 |

**冻结命名（建议）**

- `model_type`: **`mri_brain_flair_3d`**（首版）；扩展：`mri_brain_t1_3d`  
- `metrics.source`: **`nnunet_mri_brain`** 或实际引擎名（禁止与 `totalsegmentator` 混淆）  
- 首版标签集：1～3 类即可（如 FLAIR 高信号区域 / 脑实质 / 背景），不必追求 BraTS 四模态全流程

---

## 3. 架构：复用 / 改造 / 新增

| 层级 | CT 现状 | MRI 策略 | 归类 |
|------|---------|----------|------|
| Orthanc / DICOM-web | ✅ | 同左 | **复用** |
| OHIF + bootstrap | ✅ | 同左；SEG 系列同样加载 | **复用** |
| `POST /api/clinical/segmentation/jobs` | ✅ | 同 API；`model_type` + `options` 区分 | **复用** |
| `segmentation_service` / Task / 写回 | ✅ | 同左 | **复用** |
| `inference_adapter` → `/v1/segment` | ✅ | 同 URL；body 不变 | **复用** |
| `overlay` / `metrics` / `mask` 契约 | ✅ | 同 schema；`metrics.modality=mri` 建议新增 | **复用+字段** |
| DICOM SEG 导出 | ✅ CT 参考序列 | 同一 `dicom_seg_export.py`，**参考序列为所选 MRI 序列** | **复用** |
| `orthanc_client` 选片 | CT + slice count | **MRI 规则**：Modality=MR + 描述符 + 3D/层数 | **改造** |
| 推理引擎 | TotalSegmentator CLI | **MRI 专用 runner**（nnU-Net CLI / ONNX） | **新增** |
| 预处理 | TS 内置 | 重采样、强度 clip/z-score（Adapter 内） | **新增** |
| 算法注册 | 隐式 `default_organ` | **`algorithm_registry.yaml`** | **新增** |
| 前端工作台 | 统一 AI 分割按钮 | 按 study 模态过滤 `model_type` 列表 | **改造（P1）** |
| 报告模板 | 通用 + AI metrics | MRI 文案片段（FLAIR 体积等） | **改造（P2）** |
| `display_hints` | 未统一 | 建议写入 `task.result` / metrics | **新增（P0 草案）** |

---

## 4. MRI Adapter 设计（映射到代码）

### 4.1 模块位置

```
inference-service/
  adapters/
    __init__.py          # get_adapter(model_type)
    base.py              # ModalityAdapter 协议
    ct_adapter.py        # 委托现有 main._run_real_segment CT 路径（P1 抽离）
    mri_adapter.py       # MRI 选片 + 预处理 + 调 runner（P0 骨架）
  config/
    algorithm_registry.yaml
  registry.py            # 加载 YAML，解析 model_type → modality/engine
```

Backend **不**内嵌 MRI 逻辑；仅透传 `model_type` / `options`（与 CT 一致）。

### 4.2 输入

| 字段 | 说明 |
|------|------|
| `study_instance_uid` | 必填 |
| `series_instance_uid` | 强烈建议必填；为空时 Adapter 按规则自动选 **单个** 3D FLAIR 候选 |
| `model_type` | 必须为注册表中 `modality=mri` 的项，如 `mri_brain_flair_3d` |
| `options` | 见下 |

**`options`（MRI 扩展，均可选）**

```json
{
  "sequence_hint": "FLAIR",
  "require_3d": true,
  "reference_series_uid": null,
  "preprocessing": { "target_spacing_mm": [1.0, 1.0, 1.0] }
}
```

### 4.3 序列选择策略（MR）

优先级（实现于 `mri_adapter.select_series()` + 扩展 `orthanc_client`）：

1. **Modality = MR**（非 CT/SC/SR）  
2. 若提供 `series_instance_uid` → 校验属于该 study 且为 MR  
3. 自动选择时排除：scout、localizer、Phoenix、MIP、DERIVED 二次处理（复用 CT 非容积过滤思路，扩展 MR 关键词）  
4. **序列描述 / ProtocolName** 打分：  
   - FLAIR：`FLAIR`, `FL2`, `T2 FLAIR` → 权重最高（本样板）  
   - T1：`T1`, `T1W`, `MPRAGE`, `BRAVO`  
   - T2：`T2`, `T2W`  
   - DWI：`DWI`, `ADC`, `DIFF`（本样板 P0 不默认选 DWI）  
5. **容积性**：Instance 数 ≥ 20（可调）；优先各向同性或层厚最小的一组  
6. **冲突**：多组 FLAIR 3D 时取 instance 数最多者  

与 CT 差异：**不能仅按 slice count**，必须 **Modality + 序列语义 + 容积性** 组合。

### 4.4 预处理策略（P1 实现，P0 文档冻结）

| 步骤 | 说明 |
|------|------|
| DICOM → 体素 | 与 CT 相同：下载到临时目录；可用 SimpleITK / nibabel 读入 |
| 重采样 | `options.preprocessing.target_spacing_mm` 默认模型 spacing |
| 强度 | FLAIR：percentile clip + z-score 或模型文档固定范围 |
| 多序列 | **P0 不做**；P2 增加 `options.secondary_series_uids[]` + 配准 |

### 4.5 模型调用

| 方案 | 说明 |
|------|------|
| **接口** | 保持 **`POST /v1/segment`** 不变 |
| **分发** | `main.py`：`registry.resolve(model_type)` → `modality` → `get_adapter()` → `run()` |
| **CT** | `modality=ct` → 现有 TotalSegmentator 路径（**默认行为不变**） |
| **MRI** | `modality=mri` → `MriAdapter.run()` → `MriRunner`（占位：P1 接 nnU-Net） |

**单 inference-service vs 双服务**

| 方案 | 优点 | 缺点 | 建议 |
|------|------|------|------|
| **单服务 8005，多 runner** | 与现网一致；backend 零改 URL | 镜像/venv 变大；MRI/CT 依赖可冲突 | **P0～P1 推荐** |
| CT 8005 + MRI 8006 | 隔离依赖与 GPU | backend 需按 modality 选 URL | **P2** 流量上来后再拆 |

### 4.6 结果输出（与 CT 同构）

```json
{
  "mask": { "format": "nnunet_mri_v1", "dicom_seg": { "uploaded": true, "series_instance_uid": "..." } },
  "overlay": { "schema": "medimg.annotation.v1", "segments": [ ... ] },
  "metrics": {
    "source": "nnunet_mri_brain",
    "modality": "MR",
    "model_type": "mri_brain_flair_3d",
    "segment_count": 3,
    "volume_mm3": 0,
    "dicom_seg_uploaded": true
  },
  "display_hints": {
    "preferred_reference_modality": "MR",
    "seg_series_uid": "...",
    "reference_series_uid": "...",
    "viewer_note": "请在 OHIF 中选择 SEG 系列查看分割"
  }
}
```

Backend `segmentation_service` / `inference_adapter`：P1 将 `display_hints` 并入 `task.result_json`（与 `dicom_seg` 同级）。

### 4.7 显示策略

- **主路径**：与 CT 一致 — **DICOM SEG → Orthanc → OHIF**  
- **HUD**：继续 `viewerOverlay` 兜底  
- **差异**：MRI 窗宽与 CT 不同，OHIF 内 SEG 叠加在 MR 序列上时，**参考序列**应为 FLAIR 源序列；`display_hints.reference_series_uid` 供 P1 前端提示  
- 2D 多帧 US 不在本方案范围  

---

## 5. 算法注册机制

### 5.1 最小方案（P0，配置驱动）

文件：`inference-service/config/algorithm_registry.yaml`（见仓库）

- 每条记录：`model_type`, `modality`, `engine`, `adapter`, `enabled`, `description`  
- CT 现有类型显式登记，避免默认落到 MRI：

| model_type | modality | engine | adapter |
|------------|----------|--------|---------|
| `default_organ` | CT | totalsegmentator | ct |
| `total_organ` | CT | totalsegmentator | ct |
| `mri_brain_flair_3d` | MR | nnunet_mri_brain | mri |

`inference-service/registry.py`：`resolve(model_type) -> RegistryEntry`；未知类型 **400/明确错误**，禁止 silent stub（与 backend strict real 一致）。

### 5.2 Backend 侧（P1 可选）

- 只读 API：`GET /api/platform/algorithm-registry` 供工作台过滤模型列表  
- 或 startup 读取同一份 YAML 的只读副本（避免双源不一致）

### 5.3 长期方案（P2）

- DB 表 `algorithm_registry` + 版本号 + 科室启用开关  
- 多 inference 基址：`engine.inference_base_url` 字段  

---

## 6. 分阶段实施计划

### P0（本阶段交付 + 1～2 周）

- [x] 本文档冻结场景与 Adapter 设计  
- [x] `algorithm_registry.yaml` + `registry.py` + `adapters/mri_adapter.py` 骨架  
- [ ] `main.py` 入口按 `model_type` 分发（**仅当 `model_type` 为 mri_* 时走 MRI**；否则 **完全保持现有 CT 路径**）  
- [ ] Orthanc：MR 选片辅助函数（可与 CT 并列，不修改 CT 已验证逻辑）  
- [ ] 文档：公开脑 MRI DICOM 导入 Orthanc 步骤（1 页）  
- [ ] `display_hints` 字段写入 inference 响应草案（CT 也可带空 hints）

### P1（第一条 MRI 真实任务）

- 接入 nnU-Net（或科室 ONNX）权重与 `MriRunner`  
- WSL venv / 依赖与 CT 隔离（可选 venv-mri）  
- 平台 job：`completed` + `metrics.source=nnunet_mri_brain` + Orthanc **SEG**  
- 工作台：`model_type` 下拉含 MRI 项（study 含 MR 时）  
- 验收脚本：`verify-platform-segmentation.ps1 -ModelType mri_brain_flair_3d`

### P2

- 多序列 FLAIR+T1、报告 MRI 段落模板  
- 独立 inference 8006、US 协议  
- OHIF 自动跳转 SEG + 颜色映射（与 CT 共用显示优化项）

---

## 7. 验收标准（MRI 第二条样板）

| # | 标准 |
|---|------|
| 1 | 平台创建 segmentation job，`model_type=mri_brain_flair_3d` |
| 2 | inference **real** 调用 MRI 引擎（非 mock），失败则 task **failed**（strict） |
| 3 | 写回 `annotation_version` + `ai_segmentation_result`，`metrics.modality=MR` |
| 4 | 可选 `dicom_seg.uploaded=true` 且 Orthanc 有 SEG 系列 |
| 5 | OHIF 可选中 SEG，切片内可见分割（体验优化项不阻塞） |
| 6 | 报告生成可引用 MRI metrics（P2 完整模板；P1 至少 JSON 可见） |

---

## 8. 相关文档

- `docs/multimodal-platform-next-phase-plan.md` — 多模态总方案  
- `docs/totalsegmentator-integration-points.md` — CT 集成边界  
- `docs/ohif-segmentation-display-plan.md` — SEG 显示与 CT 验收  

---

**结论**：MRI 第二条样板冻结为 **3D FLAIR 脑 MRI 单序列分割**，最大化复用 CT 的任务/结果/SEG 显示链路；通过 **Adapter + algorithm_registry** 与 CT 共存，**单 inference-service 多 runner** 为当前最小路径。后续智能体按 P0→P1 清单实现即可。