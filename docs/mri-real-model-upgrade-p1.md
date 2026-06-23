# MRI 真实模型升级（P1）— nnU-Net

> 基线：MRI PV 闭环 task #28（`allow_pv_otsu_fallback=true`）。  
> 目标：`metrics.source=nnunet_mri_brain`，`inference_method=nnunet_v2_predict`。

---

## 1. 当前实现 / 升级后对照

| 环节 | 当前（PV） | 升级后（P1） |
|------|------------|--------------|
| 配置 | `MRI_NNUNET_MODEL_DIR` 空 | 指向 nnU-Net v2 训练输出目录 |
| `mri_runner.py` | 无配置 → **须** `allow_pv_otsu_fallback` 才 Otsu | 有配置 → `validate_model_dir` + `run_nnunet_predict` |
| `MriAdapter` | 默认 `allow_pv_otsu_fallback=true` | 设 `MRI_NNUNET_MODEL_DIR` 后自动走 nnU-Net |
| `metrics.source` | `mri_pv_otsu_processing` | `nnunet_mri_brain` |
| `metrics.inference_method` | `otsu_flair_largest_component` | `nnunet_v2_predict` |
| `mask.format` | `mri_nifti_v1+dicom_seg` | 同构 |
| registry | `mri_brain_flair_3d` → `engine: nnunet_mri_brain` | 不变 |

---

## 2. 代码位点

| 文件 | 职责 |
|------|------|
| `inference-service/config.py` | `mri_nnunet_model_dir` ← env `MRI_NNUNET_MODEL_DIR` |
| `inference-service/mri_nnunet.py` | `resolve_configured_model_dir`, `validate_model_dir`, `run_nnunet_predict` |
| `inference-service/mri_runner.py` | 分支：label NIfTI / nnU-Net / Otsu（仅 fallback） |
| `inference-service/adapters/mri_adapter.py` | PV 默认 `allow_pv_otsu_fallback=true`；source 映射 |
| `config/algorithm_registry.yaml` | `mri_brain_flair_3d` |

---

## 3. 路由策略（避免静默 Otsu）

```
1. options.label_nifti_path     → brats_label_reference_mv
2. MRI_NNUNET_MODEL_DIR 有效   → nnunet_v2_predict（失败则 job failed，不回退）
3. allow_pv_otsu_fallback=true → Otsu（仅 PV 过渡）
4. 否则                         → RuntimeError 明确报错
```

**MV 脚本**（无 fallback）默认走规则 4，除非显式传 `allow_pv_otsu_fallback`。

---

## 4. 配置与依赖

```bash
# inference-service/.env 或 WSL export
MRI_NNUNET_MODEL_DIR=/path/to/nnUNet_trained_model_folder
EXPORT_DICOM_SEG=true
```

权重目录需含 `checkpoint_final.pth` 或 `plans.json`（见 `validate_model_dir`）。

WSL 依赖（有权重后再装）：

```bash
pip install nnunetv2 torch
# nnUNetv2_predict 须在 PATH
```

---

## 5. 验收命令

### 5.1 配置位点（无权重，2026-06-21 已通过）

```bash
cd inference-service
python3 scripts/verify_mri_nnunet_config.py
```

期望：`OK no fallback` + `OK otsu fallback`。

### 5.2 有权重后 — 直连 PV

```bash
export MRI_NNUNET_MODEL_DIR=/your/model
python3 scripts/pv_test_mri_adapter_direct.py <studyUID> <seriesUID>
```

期望：`source=nnunet_mri_brain`，`inference_method=nnunet_v2_predict`。

### 5.3 平台 job

```powershell
# options 勿设 allow_pv_otsu_fallback 若需强制 nnU-Net
POST .../segmentation/jobs  model_type=mri_brain_flair_3d
```

---

## 6. 数据路线

| 阶段 | 数据 |
|------|------|
| 过渡 PV | BraTS 形态 NIfTI → 合成 MR DICOM（`pv_upload_brats_to_orthanc.py`） |
| 目标 | TCIA / 公开脑 MRI DICOM 入 Orthanc |

---

## 7. 环境准备结果（2026-06-21）

| 项 | WSL ts-venv39 |
|----|----------------|
| `verify_mri_nnunet_config.py` | ✅ PASS |
| `nnUNetv2_predict` | ✅ `/root/ts-venv39/bin/nnUNetv2_predict` |
| `torch` | ✅ 2.5.1+cpu |
| `MRI_NNUNET_MODEL_DIR` | ❌ 未配置 |
| **真实模型试跑** | ❌ **仅差权重目录**（非缺代码/非缺 CLI） |

## 8. 当前阻塞

| 阻塞 | 说明 |
|------|------|
| **无 nnU-Net 权重** | 下载/训练 BraTS FLAIR 模型 → 设 `MRI_NNUNET_MODEL_DIR` → `pv_test_mri_adapter_direct.py` |
| **CLI 参数** | `nnUNetv2_predict -d` 可能与本地目录布局需微调（按实际 Dataset ID 改 `mri_nnunet.py`） |

---

## 8. 下一步

1. 下载/训练 BraTS FLAIR nnU-Net v2 权重  
2. 设 `MRI_NNUNET_MODEL_DIR`，平台 job 复验  
3. 报告模板增加 MRI `nnunet_mri_brain` 摘要  
4. 可选：关闭 PV 默认 Otsu（`allow_pv_otsu_fallback=false` 为生产默认）