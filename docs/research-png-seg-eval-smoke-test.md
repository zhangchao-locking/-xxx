# Research PNG Segmentation Eval — Smoke Test (Round 2)

联调科研端外部分割 benchmark（`BENCH-PANCREAS-PNG-MINI` / dataset #5）的**真实预测 → 真实评估**链路。

## 前置条件

- PostgreSQL + 主后端已启动（8002）
- 数据集 #5 已导入：`python scripts/import-png-seg-benchmark.py`
- Python 依赖：`Pillow`, `numpy`, `scikit-learn`（推理脚本）

### 环境变量

```env
LITERATURE_SERVICE_URL=http://127.0.0.1:8010
PAPER_GENERATION_SERVICE_URL=http://127.0.0.1:8011
```

## 启动服务

```powershell
cd F:\00\medical-imaging-platform\backend
$env:LITERATURE_SERVICE_URL="http://127.0.0.1:8010"
$env:PAPER_GENERATION_SERVICE_URL="http://127.0.0.1:8011"
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload
```

前端：`cd frontend && npm run dev` → http://127.0.0.1:3000/research/experiments?datasetId=5

## 准备 prediction mask

### Identity smoke（Dice ≈ 1.0）

```powershell
python scripts/prepare-png-predictions-smoke.py
# → data/benchmarks/pancreas_png_mini/predictions_identity/
```

### 真实模型预测（Round 2 推荐）

```powershell
python scripts/run-png-seg-inference-real.py
# → data/benchmarks/pancreas_png_mini/predictions_real/
# 模型：sklearn LogisticRegression 像素分类器（128×128 训练，512 上采样）
# 元数据：predictions_real/run_config.json
```

命名必须与 GT 一一对应：`case_0001.png` … `case_0020.png`。

## 发起 PNG segmentation evaluation

### 方式 A：CLI 同步评估

```powershell
python scripts/run-png-seg-eval.py `
  --dataset-id 5 `
  --prediction-dir data/benchmarks/pancreas_png_mini/predictions_real `
  --output data/benchmarks/pancreas_png_mini/eval_predictions_real.json
```

### 方式 B：同步 API

```powershell
$headers = @{ "X-Research-User"="researcher"; "X-Research-Role"="researcher" }
$body = '{"prediction_dir":"data/benchmarks/pancreas_png_mini/predictions_real"}'
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/datasets/5/segmentation-eval" `
  -Method POST -Body $body -ContentType "application/json" -Headers $headers
```

### 方式 C：异步实验（UI / API）

UI：实验页 → **PNG 分割评估** → 填写 `prediction_dir` → **启动分割评估**

```powershell
$body = '{"dataset_id":5,"experiment_type":"png_segmentation_eval","name":"seg-eval-real","input_params":{"prediction_dir":"data/benchmarks/pancreas_png_mini/predictions_real"}}'
Invoke-RestMethod -Uri "http://127.0.0.1:8002/api/research/experiments" -Method POST -Body $body -ContentType "application/json" -Headers $headers
# 轮询 GET /api/research/experiments/{id}
```

## 结果 schema（v1.1.0）

`schema`: `medimg.research.png_segmentation_eval.v1`

| 字段 | 说明 |
|------|------|
| `dataset_id`, `dataset_code` | 数据集标识 |
| `prediction_dir` | 预测 mask 目录（绝对路径） |
| `evaluated_at` | UTC ISO 时间戳 |
| `evaluator_version` | 当前 `1.1.0` |
| `prediction_coverage` | expected / found / missing / ratio |
| `summary` | total_cases, evaluated_ok, failed |
| `aggregate` | dice/iou/precision/recall 的 mean/median/min/max |
| `cases` | 每例 case_id, gt_path, pred_path, metrics, status |
| `failures` | 失败用例单独列表 |
| `per_case`, `anomalies` | 向后兼容旧字段 |

### Round 2 验收指标（真实预测）

| 指标 | 期望值 |
|------|--------|
| evaluated_ok | 20 |
| failed | 0 |
| prediction_coverage.ratio | 1.0 |
| aggregate.dice.mean | ≈ 0.033（非 identity） |
| identity smoke dice.mean | ≈ 1.0 |

## 一键 Round 2 验收

```powershell
python scripts/run-png-round2-acceptance.py --skip-inference
# 报告：data/benchmarks/pancreas_png_mini/round2_acceptance_report.json
```

## 相关脚本

| 脚本 | 用途 |
|------|------|
| `scripts/prepare-png-seg-benchmark.py` | 从 F:\archive 抽样 20 对 |
| `scripts/import-png-seg-benchmark.py` | 注册科研数据集 |
| `scripts/prepare-png-predictions-smoke.py` | identity 预测 |
| `scripts/run-png-seg-inference-real.py` | 真实模型推理导出 |
| `scripts/run-png-seg-eval.py` | CLI 同步评估 |
| `scripts/run-png-round2-acceptance.py` | Round 2 全链路验收 |

## 接口

- `POST /api/research/datasets/{id}/segmentation-eval`
- 实验类型 `png_segmentation_eval`（`POST /api/research/experiments`）

## 常见错误

| 现象 | 原因 | 处理 |
|------|------|------|
| `prediction_dir not found` | 路径错误或相对路径不对 | 使用相对项目根的路径 |
| `prediction_missing` | 缺少 case_XXXX.png | 检查命名与 manifest sample_id |
| `size_mismatch` | pred 与 GT 尺寸不一致 | 推理脚本应上采样到 512×512 |
| 实验 result 无 seg schema | 后端未重启 | 重启 uvicorn 后重跑实验 |
