# 超声报告模板 `us_thyroid_v1`

## 触发

- 检查 `modalities` 含 `US` 且未指定 `template_code` 时自动选用
- 或显式 `template_code=us_thyroid_v1`

## structured_input 字段

| 字段 | 来源 |
|------|------|
| `report_summary` | AI 分割 metrics 内嵌（TN3K runner） |
| `detector_summary` | YOLO 检测摘要 |
| `lesion_metrics` | `area_mm2`, `max_diameter_mm`, `circularity`, `modality=US` |
| `modality` / `body_part` | 从 report_summary 提升 |

## 生成逻辑

`report_us_builder.py` + `report_generator_adapter._rules_body`（US 分支）

LLM 仍可读 compact structured_input；无 Key 时走模板草稿。

## 限制

- 非 TI-RADS 正式分级
- `risk_hint` 为演示规则，需医师复核