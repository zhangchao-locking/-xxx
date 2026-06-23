# BraTS FLAIR — MRI MV-* 验证记录

> 版本：2026-06-21  
> 范围：**MV（NIfTI 模型验证）**；不含 Orthanc / DICOM SEG（PV 阶段）。

---

## 1. 使用的数据

| 项 | 说明 |
|----|------|
| **首选公开来源** | [BraTS 2021/2023](https://www.synapse.org/#!Synapse:syn27046444) 等（需注册）；单病例 `*-flair.nii.gz` + 可选 `*-seg.nii.gz` |
| **本轮仓库内样本** | `inference-service/testdata/brats_mv_sample/` |
| **文件** | `BraTS-MV-SAMPLE-flair.nii.gz`、`BraTS-MV-SAMPLE-seg.nii.gz` |
| **格式** | NIfTI `.nii.gz`；label 为 BraTS 编码 1/2/4 |
| **为何选用** | 无院内 MR；官方 BraTS 下载需账号与体积大；**合成 BraTS 形态样本**用于 CI/本地 **真实 NIfTI IO** 验收；替换为官方文件时 **命令与契约不变** |

**替换为真实 BraTS 单例**：

```bash
# 将官方文件放到任意路径，例如：
# /data/BraTS/BratsXX_0001-flair.nii.gz
# /data/BraTS/BratsXX_0001-seg.nii.gz
python3 scripts/run_mri_mv_validation.py \
  --flair /data/BraTS/BratsXX_0001-flair.nii.gz \
  --label /data/BraTS/BratsXX_0001-seg.nii.gz \
  --out-json /tmp/mri_mv_brats.json
```

---

## 2. MRI MV 输入路径

| 入口 | 用途 | 是否影响 CT |
|------|------|-------------|
| **CLI** `scripts/run_mri_mv_validation.py` | 本地/CI 验收 | 否 |
| **HTTP** `POST /v1/mv/mri-segment` | inference 服务内 NIfTI 路径（服务端可读） | 否（独立 router） |
| **`/v1/segment`** | 仍走 Orthanc DICOM（CT + 未来 MRI PV） | CT 不变 |

**设计理由**：MV 与 CT 解耦，避免在 `SegmentRequest` 中混入本地路径污染 strict real CT；契约由 `mri_result_builder.build_mri_response` 统一。

**请求示例（HTTP）**：

```json
{
  "flair_nifti_path": "/mnt/f/00/medical-imaging-platform/inference-service/testdata/brats_mv_sample/BraTS-MV-SAMPLE-flair.nii.gz",
  "label_nifti_path": "/mnt/f/00/medical-imaging-platform/inference-service/testdata/brats_mv_sample/BraTS-MV-SAMPLE-seg.nii.gz",
  "model_type": "mri_brain_flair_3d"
}
```

---

## 3. MriRunner 实现状态

| 能力 | 状态 |
|------|------|
| 真实读取 FLAIR NIfTI | ✅ `nibabel` |
| shape / spacing / intensity 统计 | ✅ |
| FLAIR 归一化（clip + z-score） | ✅ |
| **有 label NIfTI** | ✅ 拆分为 `necrotic_core` / `edema` / `enhancing_tumor` mask；`inference_method=brats_label_reference_mv` |
| **无 label、无 nnU-Net 权重** | ✅ Otsu+最大连通域 → `flair_hyperintensity.nii.gz`；`source=mri_mv_otsu_processing`（**非临床肿瘤模型**） |
| nnU-Net 权重目录 | ⏳ 检测到路径存在但未接 loader → `NotImplementedError` |
| DICOM 目录推理 | ⏳ PV：`run_mri_segmentation` 待 DICOM→NIfTI |

---

## 4. MRI 结果契约（与 CT 同构）

| 字段 | 内容 |
|------|------|
| `overlay` | `schema=medimg.annotation.v1`，`segments[]` 含 label/color/statistics |
| `metrics` | `model_type=mri_brain_flair_3d`，`modality=MR`，`source`，`segment_count`，`validation_phase=mv_nifti`，`inference_method`，`dicom_seg_uploaded=false` |
| `mask` | `format=mri_nifti_v1`，`artifacts[]`，`input_nifti` |
| `display_hints` | `validation_phase=mv_nifti`，`dicom_seg_available=false`，`hud_recommended=true` |

---

## 5. MV-* 验收结果（2026-06-21，WSL）

| 用例 | inference_method | metrics.source | MV-* |
|------|------------------|----------------|------|
| FLAIR + label | `brats_label_reference_mv` | `brats_label_reference_mv` | **PASS** |
| FLAIR only | `otsu_flair_largest_component` | `mri_mv_otsu_processing` | **PASS** |

- 真实读取 NIfTI：✅  
- 非 stub JSON：✅（真实文件 IO + 真实 mask 写出）  
- `model_type` / `modality=MR`：✅  
- **阻塞临床声明**：无 nnU-Net 权重时 **不能**称「脑肿瘤 AI 已验收」；label 路径为 **参考分割 MV**，Otsu 为 **图像处理基线**。

---

## 6. 局限与 PV-* 下一步

| 局限 | PV 补法 |
|------|---------|
| 无 Orthanc | 合成/下载 DICOM → Orthanc |
| 无 DICOM SEG | `dicom_seg_export` + MR 参考序列 |
| `mri_adapter.run` 仍走 Orthanc | 接 `MriRunner` + `parse` 同 MV 契约 |
| nnU-Net | 配置 `nnunet_model_dir`，实现 loader |

---

## 7. 相关代码

- `mri_runner.py` — 推理与预处理  
- `mri_result_builder.py` — 契约组装  
- `mv_routes.py` — `/v1/mv/mri-segment`  
- `scripts/run_mri_mv_validation.py` — CLI 验收