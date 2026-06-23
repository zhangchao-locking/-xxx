# 自训练模型接入规范（骨架）

## Registry 字段（`inference-service/config/algorithm_registry.yaml`）

| 字段 | 说明 |
|------|------|
| `model_type` | 平台与前端使用的算法 ID |
| `modality` | CT / MR / US 等 |
| `engine` | 推理引擎标识 |
| `adapter` | `ct` / `mri` / `us` 适配器 |
| `enabled` | 是否出现在工作台可选列表 |
| `description` | 展示文案 |

扩展字段（文档约定，可按需在 registry 行内补充）：

- `model_dir` — 权重目录（环境变量或挂载路径）
- `body_part` — 部位
- `task_type` — segmentation / detection
- `supports_dicom_seg` — 是否产出 DICOM SEG
- `labels` — 标签列表

## 接入步骤

1. 在 `algorithm_registry.yaml` 增加条目（先 `enabled: false` 联调）。
2. 实现或扩展 `inference-service/adapters/*_adapter.py` 的 runner。
3. 确认 `POST /v1/segment` 返回 `overlay` + `metrics`（平台 annotation version 依赖）。
4. 配置 `SEGMENTATION_SERVICE_URL`，平台 `GET /api/clinical/segmentation/algorithms` 会代理列表。
5. 用 `scripts/verify-segmentation-algorithms.py`（如有）或 curl 验证。

## 示例占位

- `spine_seg_demo` — 骨科脊柱（disabled）
- `brain_lesion_demo` — 神经 MR 病灶（disabled）

## 验收

- inference `GET /v1/algorithms` 含新条目
- 工作台 AI 分割下拉可选（`enabled: true` 后）
- 分割任务完成后 annotation set 出现 `source=ai` 版本