# brain_lesion_demo — demo 与真实 runner 接入

## 当前状态

| 项 | 值 |
|----|-----|
| `model_type` | `brain_lesion_demo` |
| 入口 | `adapters/brain_lesion_adapter.run_brain_lesion_segment` |
| 无权重时 | `runner_mode=demo_fallback`（`demo_adapter` 契约输出） |
| 有权重时 | 调用 `run_brain_lesion_real`（当前 `NotImplementedError`，需实现推理） |

## 配置权重

1. Registry `model_dir` 或环境变量：

```bash
export BRAIN_LESION_MODEL_DIR=/path/to/nnunet_or_weights
```

2. 目录内需存在其一：`dataset.json`、`plans.pkl`、`checkpoint_final.pth`、`model.onnx`、`weights.pt`

3. 实现 `run_brain_lesion_real()` 内推理（参考 `mri_adapter` / nnU-Net），返回统一：

- `mask`, `overlay`, `metrics`, `display_hints`, 可选 `dicom_seg`

## 仅 demo、禁止静默假推理

请求 options：`{"require_real_weights": true}` → 无权重时 **FileNotFoundError**（平台任务失败并记录错误）。

## 验证

```bash
# 算法列表应含 brain_lesion_demo + runner_mode
curl -s http://127.0.0.1:8005/v1/algorithms | jq '.algorithms[] | select(.model_type=="brain_lesion_demo")'

python scripts/verify-segmentation-algorithms.py
```

工作台选 `brain_lesion_demo` 跑分割 → annotation `source=ai`，`metrics.runner_mode=demo_fallback`。

## 替换点（勿改平台主链路）

只改：`inference-service/adapters/brain_lesion_adapter.py` 的 `run_brain_lesion_real`。