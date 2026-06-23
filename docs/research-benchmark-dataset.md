# 科研基准数据集说明（Dataset #4）

## 概览

| 项 | 值 |
|----|-----|
| 数据集 ID | **4**（平台默认 benchmark cohort） |
| 目标样本数 | ≥10（当前平台 Study 全量纳入） |
| 来源 | 平台已导入 DICOM / US native 病例 |
| 标签状态 | **无真实临床 outcome_label** |

## 样本构成（典型）

| 模态 | 约计 | 说明 |
|------|------|------|
| CT | ~8 | 含真实 527-slice 腹部 CT（smoke 用例） |
| US | ~6 | `US.NATIVE` demo 超声 |
| MR | 0–1 | 视 BrATS 导入情况而定 |

> 运行 `python scripts/backfill-study-modalities.py` 后 `Study.modalities` 与 Series 对齐。

## 标签定义

| 字段 | 状态 | 用途 |
|------|------|------|
| `outcome_label` | **不可用**（`label_status: unavailable`） | 勿用于临床结论 |
| `modality` / `primary_modality` | 已写入 anonymized payload | `label_mode=modality_binary`（CT=0, 非CT=1） |
| `platform_proxies.has_ai_segmentation` | 平台派生（0/1） | `label_mode=platform_proxy`，**非临床结局** |
| `synthetic_demo` | 哈希派生 | 仅演示/联调 |

## 可支持实验

- ✅ 特征提取（feature-service + fallback）
- ✅ 特征筛选（variance / correlation / univariate / LASSO）
- ✅ ML 建模（LR / SVM / RF / XGBoost）
- ✅ 论文 outline runner
- ✅ Camyla skeleton
- ⚠️ 分层 train/test：小样本时自动取消 stratify
- ❌ 真实预后/病理标签的临床验证研究

## 维护脚本

```powershell
# 1. 回填 Study.modalities
python scripts/backfill-study-modalities.py

# 2. 将全部 Study 加入 dataset #4 并刷新 anonymized payload
python scripts/seed-benchmark-dataset.py 4
```

## 已知局限

1. **无真实 outcome_label** — 不能声称预测临床结局。
2. **modality_binary 类不平衡** — CT 远多于 US，ML 指标仅供链路验证。
3. **部分 CT 小样本**（如 TEST001）分割可能因 DICOM 质量问题失败。
4. **AI 分割覆盖率不均** — `platform_proxy` 标签反映平台状态而非病种。
5. **样本量仍偏小** — 适合方法学演示，不适合发表级统计。

## 下一步补数据

1. 导入带标注结局的脱敏队列（CSV：`study_uid,outcome_label`）。
2. 统一 worklist 模态标签与 Orthanc Series。
3. 扩大至 30+ 例并保证双类均衡（若做二分类）。
4. 对接真实 radiomics 器官 ROI（非全腹 TotalSegmentator 体积）。
