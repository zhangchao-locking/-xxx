# 无院内真实 MRI 数据条件下的推进方案

> 版本：2026-06-21  
> 前提：CT + TotalSegmentator + DICOM SEG 样板已验收；**本轮不要求**院内 MR DICOM 入库与临床真实验收。  
> 目标：把 **MRI 平台接入骨架**做完，并用 **公开数据**规划第二条样板的 **真实验证**路径。

---

## 一、两条路径（必须区分）

| 路径 | 依赖数据 | 本轮目标 | 完成标志 |
|------|----------|----------|----------|
| **A. 平台接入骨架** | 无 MRI 亦可 | 注册表、Adapter、契约、分发、文档、单测/冒烟 | 代码与契约评审通过；CT 回归不受影响 |
| **B. 真实样板验证** | 公开或院内 DICOM/NIfTI | 端到端 `completed` + 可选 SEG + OHIF | **不强制院内**；优先公开脑 FLAIR |

**原则**：A 先闭环；B 用公开数据替代院内，分 **NIfTI 模型验证** 与 **DICOM 平台验证** 两小步。

---

## 二、现在能做什么（不依赖院内 MRI）

### 2.1 平台与 inference（已具备或本轮可收尾）

| 项 | 状态 | 说明 |
|----|------|------|
| `algorithm_registry.yaml` | ✅ | `mri_brain_flair_3d` → MR / mri adapter |
| `registry.py` + `dispatch_by_model_type` | ✅ | CT 走 `ct_adapter`；MRI 走 `mri_adapter` |
| `MriAdapter.select_series` | ✅ | 有 Orthanc MR 时可选 FLAIR；**无 MR study 时本函数不会被成功路径调用** |
| `MriAdapter.run` | P0 | 明确 `NotImplementedError`（引擎未接），任务 **failed** 可诊断 |
| `display_hints` | ✅ | inference → backend → `task.result` |
| `metrics.modality` | ✅ CT 已写 MR 待 P1 runner |
| 文档 | ✅ | `mri-second-sample-chain-plan.md` + 本文 |

### 2.2 本轮可继续完成的骨架工作（仍无需院内 MRI）

1. **`GET /health` 或 `/v1/algorithms`**（可选）：列出 registry 中 enabled 的 `model_type`（只读，供工作台 P1）。  
2. **单元测试**：`registry.resolve`、`MriAdapter` 选片打分逻辑（mock Orthanc JSON）。  
3. **契约文档**：冻结 `options` 与 `display_hints` JSON schema（见 §五）。  
4. **`MriRunner` 接口**：`run(nifti_path | dicom_dir, out_dir) -> overlay/metrics` 空实现 + 文档，便于 P1 接 nnU-Net。  
5. **CT 回归**：任意 CT study 跑 `total_organ`，确认分发未破坏 SEG。

### 2.3 用「假数据」能做的平台层测试

| 测试 | 做法 |
|------|------|
| Job 创建 | `POST .../jobs` + `model_type=mri_brain_flair_3d` → pending/running |
| 失败语义 | inference 未接引擎 → **failed** + `error_message` 含 `NotImplementedError` / engine 名（strict real） |
| 注册表 | 脚本读取 YAML，断言三条算法存在 |

**注意**：没有 MR series 时，若在 **有 MR 的 Orthanc study** 上测选片，需要公开 DICOM（§三）；否则仅测注册与失败路径即可。

---

## 三、现在不能做什么（诚实边界）

| 不能 | 原因 |
|------|------|
| 宣称「MRI 第二条样板已验收」 | 无引擎权重 + 无完整 B 路径跑通 |
| 院内 FLAIR 临床闭环演示 | 无院内 MR DICOM |
| OHIF 上展示真实 MRI SEG | 需 Orthanc 内有 MR 源序列 + SEG 上传成功 |
| 多序列 BraTS 四模态融合 | 超出单序列 FLAIR 冻结范围 |
| 用 mock 冒充 `metrics.source=nnunet_mri_brain` 通过 B 路径验收 | 与 strict real 原则冲突；开发 mock 仅用于 **inference mock 模式** 联调 UI，不算样板验收 |

---

## 四、公开 MRI 数据集评估（脑 FLAIR 单序列优先）

### 4.1 推荐优先级

| 数据集 | 格式 | FLAIR / 脑 | 许可 | 平台 B 路径适用性 | 建议 |
|--------|------|------------|------|-------------------|------|
| **BraTS 2021/2023**（训练集） | 主要为 **NIfTI**（多模态：flair, t1, t1ce, t2） | ✅ 含 `*-flair.nii.gz` | 研究许可、需注册 | **模型验证首选**；DICOM 需转换 | **P1 模型验证 #1** |
| **IXI**（部分子集） | NIfTI + 少量 DICOM 说明 | T1/T2 为主，FLAIR 子集因版本而异 | 开放研究 | 模型为主；FLAIR 需确认子集 | 备选 |
| **TCIA** 部分脑肿瘤集合 | 常为 DICOM | 视集合而定 | TCIA 政策 | **DICOM→Orthanc 最直接** | 若有 FLAIR 系列则 **平台验证 #1** |
| **Medical Segmentation Decathlon Task01 BrainTumour** | NIfTI | 多模态含 FLAIR 通道 | 开放 | nnU-Net 生态友好 | 与 BraTS 类似，作引擎冒烟 |

### 4.2 冻结的公开数据策略（本轮）

1. **模型与预处理验证**：从 **BraTS** 取 1 例 `*-flair.nii.gz` + 对应 label（若有），在 WSL 跑通 **nnU-Net 推理或占位 ONNX** → 输出 NIfTI mask → 本地 `result_parser` 风格 JSON（**不经过 Orthanc**）。  
2. **平台 DICOM 验证**：  
   - **优先**：TCIA 或 BraTS 官方/社区 **DICOM 转换包**（若获取成本高，见 4.3）。  
   - **次选**：用 `dicomifier` / `nifti2dicom` 将 1 例 FLAIR NIfTI + 参考 DICOM 头 **合成研究用 DICOM 序列** → POST Orthanc → 再走现有 CT 同款 job 链路。

### 4.3 公开数据「主要是 NIfTI」时的两阶段路径

```
阶段 1 — 模型验证（无 Orthanc）
  BraTS *-flair.nii.gz
    → MriRunner (nnU-Net / 预训练权重)
    → pred.nii.gz
    → 脚本校验 Dice/体积 / overlay JSON 与 CT 契约一致

阶段 2 — 平台验证（补 DICOM 壳）
  方案 2a: 下载/转换 DICOM 序列 → Orthanc → studyUID
  方案 2b: NIfTI → 合成 DICOM（同一 StudyInstanceUID）→ Orthanc
    → POST /v1/segment (model_type=mri_brain_flair_3d, real)
    → MriAdapter 选片 → MriRunner（读已下载 DICOM 或内部转 NIfTI）
    → overlay + metrics + EXPORT_DICOM_SEG
    → 平台 job completed → OHIF 选 SEG

阶段 3 — 院内替换（未来）
  仅替换 Orthanc 数据源；registry / Adapter / 契约不变
```

**关键**：NIfTI 阶段证明 **引擎与结果契约**；DICOM 阶段证明 **与 CT 相同的平台与 OHIF 路线**。

---

## 五、结果与 display_hints 契约（骨架已接入）

### 5.1 inference 响应（与 CT 对齐）

必填：`mask`, `overlay`, `metrics`。  
MRI 建议字段：

```json
{
  "metrics": {
    "source": "nnunet_mri_brain",
    "modality": "MR",
    "model_type": "mri_brain_flair_3d",
    "segment_count": 0,
    "dicom_seg_uploaded": false
  },
  "display_hints": {
    "study_instance_uid": "...",
    "reference_series_uid": "...",
    "seg_series_uid": null,
    "preferred_reference_modality": "MR",
    "viewer_note": "请在 OHIF 左侧选择 Modality=SEG 的系列查看 AI 分割"
  }
}
```

### 5.2 backend `task.result_json`

与 CT 一致，可含：`annotation_version_id`, `metrics`, `dicom_seg`, **`display_hints`**（已从 `inference_adapter` 透传）。

### 5.3 P1 工作台（无数据也可先设计）

- `model_type` 列表来自 registry API；  
- study 无 MR 时灰显 `mri_brain_flair_3d` 或提示「需 MR 序列」。

---

## 六、下一阶段验收方式

### 6.1 骨架验收（无 MRI 数据，本轮可签字）

| ID | 检查项 |
|----|--------|
| SK-1 | `algorithm_registry.yaml` 含 CT×2 + MRI×1 |
| SK-2 | `model_type=mri_brain_flair_3d` 命中 MRI adapter，**不**走 TotalSegmentator |
| SK-3 | CT `total_organ` job 仍 `totalsegmentator` + 可选 SEG |
| SK-4 | `display_hints` 出现在 CT 完成任务的 inference 响应与（重启 backend 后）`task.result` |
| SK-5 | 文档齐全：多模态总方案 + MRI 实施方案 + 本文 |

### 6.2 公开数据 — 模型验收（NIfTI，无平台）

| ID | 检查项 | 状态 |
|----|--------|------|
| MV-1 | 1 例 BraTS FLAIR NIfTI 推理完成，产出 mask NIfTI | ✅ 见 `mri-brats-flair-mv-validation.md` |
| MV-2 | 转换为 `overlay.segments` + `metrics` 符合 `medimg.annotation.v1` | ✅ |
| MV-3 | 记录权重来源、spacing、预处理参数 | ✅ `metrics.preprocessing` |

入口：`scripts/run_mri_mv_validation.py` 或 `POST /v1/mv/mri-segment`。

### 6.3 公开数据 — 平台验收（DICOM in Orthanc）

| ID | 检查项 |
|----|--------|
| PV-1 | Orthanc 中 1 个 MR study（公开或合成 DICOM） |
| PV-2 | 平台 job `mri_brain_flair_3d` → **completed**（非 NotImplemented） |
| PV-3 | `metrics.source` 为真实引擎名；`modality=MR` |
| PV-4 | 可选：`dicom_seg_uploaded=true` + Orthanc SEG 系列 |
| PV-5 | OHIF 手动选 SEG（颜色优化仍为 P1 显示项） |

### 6.4 院内验收（显式后置）

- 条件：科室提供脱敏 MR DICOM + 合规审批。  
- 标准：与 **PV-*** 相同，仅数据源替换。

---

## 七、执行顺序建议（给后续智能体）

1. 收尾骨架：registry 列表 API（可选）、MriRunner 接口文件、选片单测。  
2. 下载 BraTS 1 例 FLAIR + label → **MV-***。  
3. 接 `MriRunner` 到 `MriAdapter.run`（替换 NotImplemented）。  
4. 合成或下载 DICOM → Orthanc → **PV-***。  
5. 前端 `model_type` 过滤（P1）。  
6. 院内数据到位后重复 PV，不写新架构。

---

## 八、相关文件

| 路径 | 用途 |
|------|------|
| `inference-service/config/algorithm_registry.yaml` | 算法注册 |
| `inference-service/adapters/mri_adapter.py` | MRI 选片 + run 入口 |
| `inference-service/display_hints.py` | 显示提示 |
| `docs/mri-second-sample-chain-plan.md` | MRI 场景与 Adapter 设计 |
| `docs/multimodal-platform-next-phase-plan.md` | 多模态总览 |

---

**结论**：在 **无院内 MRI** 时，应全力完成 **路径 A（骨架）** 并用 **BraTS FLAIR NIfTI → 模型验证 → DICOM 入 Orthanc → 平台/OHIF 验证** 作为路径 B；不把「等院内数据」作为当前阻塞项。