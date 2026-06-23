# 多模态医学影像 AI 平台 — 正式交付状态（2026-06-21）

> 用途：导师汇报 / 下一阶段排期 / 与完整方案差距说明。

---

## 一、当前稳定到什么程度

| 层级 | CT | MRI |
|------|-----|-----|
| Orthanc + OHIF | ✅ | ✅（合成 MR DICOM PV） |
| strict real inference | ✅ TotalSegmentator | ✅ Otsu PV（`allow_pv_otsu_fallback`） |
| platform job completed | ✅ #29 | ✅ #28 |
| annotation / mask / AiSegmentationResult | ✅ | ✅ |
| DICOM SEG | ✅ | ✅ |
| 工作台 API（active-bundle / HUD 数据） | ✅ | ✅ |
| artifacts HTTP | ✅ masks/29、28 **200**（backend 重启后） |
| 工作列表真实字段 | ✅ `GET /api/studies` 聚合见 `worklist-real-data-mapping.md` |

**结论**：**双模态平台样板**在「任务 → 写回 → 标准路径读 mask → 标注 bundle」层 **已稳定**；显示层为 **可演示 + 体验待优化**。

---

## 二、距离「完整方案」还差什么（P3 规划，本轮未实现）

| 模块 | 现状 | 差距 |
|------|------|------|
| **患者端** | 有 patient-sync API 雏形 | 只读 SEG/报告、门户闭环未产品化 |
| **科研端** | research 路由存在 | 与多模态任务、导出未深度联动 |
| **结构化报告** | 规则/LLM 报告有 | CT/MRI 分割 metrics 模板未分模态完善 |
| **模型治理** | YAML registry | 无 DB 版本、灰度、科室开关 |
| **运维监控** | 文档排障 | 无统一健康探针、日志聚合、告警 |
| **US** | 协议 + `us_adapter` 占位 | 无样板 job |
| **MRI 临床级** | nnU-Net 代码就绪 | **缺权重目录** |

---

## 三、最优先下一步（建议顺序）

1. **演示**：按 `productization-next-step.md` §6 做浏览器实点（可选录屏）  
2. **MRI P1**：配置 `MRI_NNUNET_MODEL_DIR` → 平台 job `metrics.source=nnunet_mri_brain`  
3. **体验并行**：OHIF SEG 引导/配色（不阻塞闭环结论）  
4. **P2 US**：启用 `us_mock_v1` 走通 mock job  
5. **P3**：患者/科研/治理按导师范围排期  

---

## 四、关键证据索引

| 文档 | 内容 |
|------|------|
| `e2e-acceptance-segmentation.md` §4 | CT #29 / MRI 工作台 API |
| `mri-pv-validation-plan.md` | MRI #28 PV |
| `mri-real-model-upgrade-p1.md` | nnU-Net P1 |
| `us-compatibility-plan.md` | US P2 |
| `productization-next-step.md` | 演示与排障 |

## 五、复现命令

```powershell
.\scripts\restart-backend-8002.ps1
.\scripts\verify-dual-modality-regression.ps1
```

```bash
# WSL
python3 inference-service/scripts/verify_mri_nnunet_config.py
```

---

## 六、本轮新增能力（2026-06 连续迭代）

| 能力 | 状态 | 说明 |
|------|------|------|
| 报告 × 修订标注 | ✅ | `report_annotation_summary.py`；`structured_input` 含 `annotation_summary`、labels、lesion_items |
| 报告优选规则 | ✅ | imported/ai_corrected > manual > ai；`GET .../annotation-recommendation` |
| 报告重生成提示 | ✅ | `GET .../reports/{id}/regeneration-hint`；前端橙字提示，不自动覆盖 |
| LLM 报告草稿 | ⚙️ 可配置 | `report_llm_adapter.py`；JSON/纯文本安全回落；见 `docs/report-llm-config.md` |
| 修订版影响正文 | ✅ | `report_findings_builder.py`；纯 AI vs imported 结论/所见可区分 |
| 自训练模型样板 | ✅ | `brain_lesion_adapter.py`（demo_fallback + `run_brain_lesion_real` 槽位）；见 `docs/brain-lesion-model-upgrade.md` |
| 多算法列表 | ✅ | `GET /api/clinical/segmentation/algorithms`；`verify-segmentation-algorithms.py` |
| LabelStudio 全链路 | ✅ | prelabel → task payload → API/degraded → webhook/import；标注 Tab 可刷新会话 |
| 专科模块（最小动态） | ✅ | `resolveSpecialtyModule`；顶栏模块名；默认算法联动 |
| US TN3K 甲状腺样板 | ✅ 2D 原生 | `us_tn3k_*` + `Us2dNativeViewer`；JPG/PNG `us_native_image`；`us_thyroid_v1`；见 `docs/us-tn3k-integration-plan.md` |
| OHIF 标注回流 | ⚙️ 骨架 | `useOhifAnnotationDraft.ts`；`docs/ohif-annotation-draft.md` |
| 工作台字段收口 | ✅ | `primary_modality` / `exam_time` / `patient_sex_display` |

### 配置（LLM 报告，可选）

```env
LLM_PROVIDER=qwen
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_API_KEY=
LLM_MODEL=qwen-plus
# 或沿用 REPORT_LLM_URL + REPORT_LLM_API_KEY
REPORT_FALLBACK_RULES=true
```

### 最小回归脚本

```bash
python scripts/verify-report-annotation-link.py --studyUID <StudyInstanceUID>
python scripts/verify-labelstudio-roundtrip.py --studyUID <StudyInstanceUID>
python scripts/verify-segmentation-algorithms.py
python scripts/verify-report-llm.py --probe
python scripts/verify-report-llm.py --studyUID <StudyInstanceUID>
python scripts/verify-brain-lesion-demo.py
python scripts/convert-us-images-to-dicom.py <images> -o data/synthetic-us-dicom
python scripts/verify-us-tn3k-model.py
python scripts/verify-us-platform-roundtrip.py --studyUID <UID> --segment --report
```

### 限制（诚实说明）

- LLM 未配置时始终走模板/rules，不报错
- `brain_lesion_demo` 为 demo runner（非真实权重）；`spine_seg_demo` 仍 disabled
- OHIF 草稿尚未 POST 为 annotation version
- 报告正文尚未按 LLM 自动区分 CT/MRI 专科模板
- OHIF 内标注回流仅有消息类型，无保存 API