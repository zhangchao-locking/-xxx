# Pancreas PNG Mini Benchmark — 验收报告

## 概述

从 `F:\archive` 的 **positive** 子集抽取 20 对 PNG 图像 + 二值 mask，整理为科研端外部 2D 分割 benchmark，**不经过 DICOM / Orthanc / 临床 Viewer**。

| 项 | 值 |
|----|-----|
| 输出根目录 | `data/benchmarks/pancreas_png_mini` |
| manifest | `data/benchmarks/pancreas_png_mini/manifest.json` |
| validation | `data/benchmarks/pancreas_png_mini/validation_report.json` |
| 科研 dataset ID | **5** |
| dataset code | `BENCH-PANCREAS-PNG-MINI` |
| 样本数 | **20**（仅 positive，未含 negative 对照） |

## 抽取的 20 个源样本（archive 编号）

| case | source_id | 源文件 |
|------|-----------|--------|
| case_0001 | 00573 | img_00573.png ↔ mask_00573.png |
| case_0002 | 00747 | img_00747.png ↔ mask_00747.png |
| case_0003 | 00763 | img_00763.png ↔ mask_00763.png |
| case_0004 | 01847 | img_01847.png ↔ mask_01847.png |
| case_0005 | 01998 | img_01998.png ↔ mask_01998.png |
| case_0006 | 02070 | img_02070.png ↔ mask_02070.png |
| case_0007 | 02253 | img_02253.png ↔ mask_02253.png |
| case_0008 | 02870 | img_02870.png ↔ mask_02870.png |
| case_0009 | 04605 | img_04605.png ↔ mask_04605.png |
| case_0010 | 04642 | img_04642.png ↔ mask_04642.png |
| case_0011 | 05473 | img_05473.png ↔ mask_05473.png |
| case_0012 | 06095 | img_06095.png ↔ mask_06095.png |
| case_0013 | 09595 | img_09595.png ↔ mask_09595.png |
| case_0014 | 12598 | img_12598.png ↔ mask_12598.png |
| case_0015 | 13519 | img_13519.png ↔ mask_13519.png |
| case_0016 | 14525 | img_14525.png ↔ mask_14525.png |
| case_0017 | 15296 | img_15296.png ↔ mask_15296.png |
| case_0018 | 16525 | img_16525.png ↔ mask_16525.png |
| case_0019 | 16719 | img_16719.png ↔ mask_16719.png |
| case_0020 | 16726 | img_16726.png ↔ mask_16726.png |

随机种子：`42`（可复现）。

## 数据校验结果

| 检查项 | 结果 |
|--------|------|
| archive 扫描图像数 | 6882 |
| archive 扫描 mask 数 | 6882 |
| 成功配对（positive） | 6882 / 6882 |
| 缺失配对 | **0** |
| 孤立 mask | **0** |
| 尺寸不一致 | **0**（全部 512×512） |
| 非二值 mask | **0**（唯一像素值 `[0, 255]`） |
| 全部配对成功 | **是** |

原始 `F:\archive` **未被修改**；仅复制到项目内 `images/`、`masks/`。

## 目录结构

```
data/benchmarks/pancreas_png_mini/
  manifest.json
  validation_report.json
  images/case_0001.png … case_0020.png
  masks/case_0001.png … case_0020.png
  predictions_identity/   # smoke：GT 复制为预测
```

## 科研端接入（已完成）

### 1. 数据准备

```powershell
cd F:\00\medical-imaging-platform
python scripts/prepare-png-seg-benchmark.py --sample-size 20 --seed 42
```

### 2. 注册数据集

```powershell
python scripts/import-png-seg-benchmark.py
# 或 API（backend 8002 运行时）：
python scripts/import-png-seg-benchmark.py --api http://127.0.0.1:8002
```

API：`POST /api/research/datasets/import-png-benchmark`

```json
{
  "manifest_path": "data/benchmarks/pancreas_png_mini/manifest.json"
}
```

### 3. 分割评估 smoke（identity 预测 = 完美 Dice）

```powershell
python scripts/prepare-png-predictions-smoke.py
cd backend
python -c "
from app.core.database import SessionLocal
from app.services.research_png_seg_eval import evaluate_png_segmentation_dataset
db = SessionLocal()
r = evaluate_png_segmentation_dataset(db, 5, 'data/benchmarks/pancreas_png_mini/predictions_identity')
print(r['summary'], r['aggregate']['dice'])
db.close()
"
```

API：`POST /api/research/datasets/5/segmentation-eval`

```json
{
  "prediction_dir": "data/benchmarks/pancreas_png_mini/predictions_identity"
}
```

**已验证**：20/20 cases OK，identity 预测 Dice mean = **1.0**。

## 第二轮：真实预测 + PNG 特征（已验收）

### 真实分割推理

```powershell
python scripts/run-png-seg-inference-real.py
```

- 模型：`sklearn_logistic_pixel_v1`（archive 50 例训练，排除 benchmark holdout）
- 输出：`predictions_real/` + `run_config.json`
- 评估：`python scripts/run-png-seg-eval.py --dataset-id 5 --prediction-dir data/benchmarks/pancreas_png_mini/predictions_real`
- 结果文件：`eval_predictions_real.json`
- **真实 Dice mean ≈ 0.033**（非 identity；identity=1.0）

### PNG 特征实验

- feature-service `png_basic` extractor（读 `provenance_json.image_path` / `mask_path`）
- 实验 #25：`extractor=png_basic+structured_metrics`，17 特征 × 20 样本
- 详见 [research-png-feature-smoke-test.md](./research-png-feature-smoke-test.md)

### 一键第二轮验收

```powershell
python scripts/run-png-round2-acceptance.py
```

报告：`round2_acceptance_report.json`

## 字段映射

| manifest 字段 | 科研端落点 |
|---------------|------------|
| `dataset_name` | `research_dataset.name` |
| `dataset_code_hint` | `research_dataset.code` |
| `task_type` | `filter_criteria_json.task_type` |
| `sample_id` | `provenance_json.sample_id` |
| `image_path` / `mask_path` | `provenance_json` + 绝对路径 |
| `label_type=binary_mask` | `provenance_json.label_type` |
| `source_type=external_png_segmentation` | `research_dataset.source` + provenance |
| `study_instance_uid` | `research_dataset_member.study_instance_uid` |

## 未纳入项（刻意）

- **negative 样本**（无 mask / 空 mask）：第一版未纳入；待确认空 mask 流程稳定后再加 5–10 例对照。
- **临床 DICOM 链路**：不适用本 benchmark。
- **nnU-Net 3D 训练**：数据为 2D PNG，需单独适配。

## 下一步

1. 在科研 UI 实验页 `?datasetId=5` 查看分割评估实验 #24、特征实验 #25。
2. 替换 `predictions_real` 为更强 2D 分割模型输出后重跑 `run-png-seg-eval.py`。
3. 补齐 PyRadiomics PNG 路径（当前仅基础 `png_basic` 特征）。
4. 可选：negative cohort + `has_mask=false`。
