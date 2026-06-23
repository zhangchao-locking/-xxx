# US（超声）兼容落地方案

> 基线：CT/MRI 共用 clinical job、annotation、inference `/v1/segment`、display_hints。  
> **P2 目标**：协议与注册表落地；**不要求**本轮真实 US 模型。

---

## 1. US 与 CT/MRI 差异

| 维度 | CT/MRI | US |
|------|--------|-----|
| 维度 | 3D 容积为主 | 2D 帧 / 多帧 / 视频 |
| DICOM | 标准容积序列 | US Image Storage，帧时间、区域 |
| AI 输出 | 体素 mask → SEG | 轮廓、框、分类、关键帧 |
| 显示 | OHIF SEG 为主 | 2D overlay / SR；SEG 仅 3D 重建场景 |
| 选序列 | slice 数 / FLAIR | 帧数、非 scout |

---

## 2. UsAdapter（规划）

**位置**：`inference-service/adapters/us_adapter.py`（P2 骨架）

| 环节 | 说明 |
|------|------|
| **输入** | `study_instance_uid` + `series_instance_uid`；`options.frame_index` / `key_frame` |
| **选序列** | `Modality=US`；排除 thumbnail；可选最大帧数 |
| **预处理** | 单帧 uint8/16 → 模型输入尺寸 |
| **推理** | P2 mock → P2+ 分类/检测 ONNX |
| **输出** | 见 §3 契约 |
| **SEG** | 默认 **不** 强制；`display_hints.hud_recommended=true` |

---

## 3. US 最小结果契约

与 CT/MRI 同顶层字段：

```json
{
  "overlay": {
    "schema": "medimg.annotation.v1",
    "type": "US",
    "segments": [],
    "contours": [{ "frame_index": 0, "points": [[x,y], ...], "label": "lesion" }],
    "boxes": [{ "frame_index": 0, "xyxy": [], "label": "", "confidence": 0.9 }]
  },
  "metrics": {
    "modality": "US",
    "model_type": "us_mock_v1",
    "source": "us_mock",
    "frame_index": 0,
    "classification": { "label": "normal", "confidence": 0.85 }
  },
  "mask": { "format": "us_artifact_v1", "artifacts": ["frame0_overlay.json"] },
  "display_hints": {
    "validation_phase": "pv_us",
    "dicom_seg_available": false,
    "hud_recommended": true,
    "viewer_note": "US：请在工作台 HUD / 2D 层查看；OHIF 以原始 US 序列为先"
  }
}
```

---

## 4. algorithm_registry（预留）

```yaml
- model_type: us_mock_v1
  modality: US
  engine: us_mock
  adapter: us
  enabled: false
  description: "P2: protocol smoke only"
```

---

## 5. P2 最小落地路径

1. **P2-a**：`us_adapter` mock → 平台 job `completed` + JSON overlay（无 Orthanc 3D）  
2. **P2-b**：1 例公开 US DICOM → Orthanc → 选帧推理  
3. **P2-c**：工作台 2D canvas overlay（或延续 HUD）  
4. **P3**：真实临床 US 模型 + 版本治理  

---

## 6. 验收标准（P2）

| ID | 标准 |
|----|------|
| US-1 | `model_type=us_*` 不走 CT/MRI adapter |
| US-2 | platform job completed + annotation 写回 |
| US-3 | `metrics.modality=US` |
| US-4 | 文档与 registry 条目一致 |

---

## 7. 代码骨架（2026-06-21）

| 项 | 状态 |
|----|------|
| `algorithm_registry.yaml` `us_mock_v1` | `enabled: false` |
| `adapters/us_adapter.py` | 占位，`NotImplementedError` 明确 P2 |
| 对 CT/MRI | 无分发（enabled=false） |

## 8. 相关文档

- `docs/multimodal-platform-next-phase-plan.md` — 五层架构  
- `docs/productization-next-step.md` — CT/MRI 演示