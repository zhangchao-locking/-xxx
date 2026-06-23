# OHIF 分割显示方案（路线 A：DICOM SEG）

## 技术路线选择

| 方案 | 选择 | 原因 |
|------|------|------|
| **A：DICOM SEG → Orthanc → OHIF** | ✅ 已实施 | 标准 DICOM；OHIF 自带 SEG 加载；不依赖改 OHIF 源码 |
| B：iframe 内注册体素 overlay | ❌ 未选 | 跨域 3000/3003，无法注入 OHIF React 扩展；postMessage 无法画 mask |

## 数据流

```
TotalSegmentator NIfTI (real)
  → inference-service/dicom_seg_export.py (highdicom LABELMAP, 默认最多 12 器官)
  → Orthanc POST /instances
  → mask.dicom_seg + task.result.dicom_seg
  → 前端 reloadViewer()（QIDO 拉新 SEG 系列）
  → OHIF：用户在 study 下选择 Modality=SEG 的系列，在切片上看到分割层
```

并行保留：

- **annotation overlay JSON** → 平台标注/报告
- **ViewerOverlayHud** → 父页面图例兜底（可勾选关闭）

## 配置（inference-service）

```env
EXPORT_DICOM_SEG=true
DICOM_SEG_MAX_SEGMENTS=12
```

WSL 真实环境需安装：

```bash
pip install highdicom==0.4.0 scipy==1.11.4
```

## 真实验收记录（2026-06-21）

| 项 | task #22 |
|----|----------|
| status | completed |
| metrics.source | totalsegmentator |
| metrics.dicom_seg_uploaded | **true** |
| Orthanc SEG | orthanc_id `578a7c12-5662d18c-63fbef2d-746952eb-951ed6a5`, SeriesUID `1.2.826.0.1.3680043.8.498.95829901961893311705275481433691256645`, Instances=1 |
| 阻塞修复 | highdicom **0.22.0**；uint8 labelmap `(frames,H,W)`；参考 DICOM `PatientBirthDate=ANONYMOUS` 清洗 |

task #19 失败原因：`dicom_seg_error`: `Unable to convert 'ANONYMOUS' to 'DA' object`（已在 `dicom_seg_export._sanitize_reference_dataset` 修复）。

## 验收步骤

1. strict real 下对已有 CT study 触发 AI 分割（或新 job）。
2. 任务 `completed` 且 `result.dicom_seg.uploaded=true`（或 `metrics.dicom_seg_uploaded=true`）。
3. Orthanc 中同一 Study 下出现 **SEG** 系列。
4. 工作台提示「DICOM SEG 已入 Orthanc」并自动刷新 iframe。
5. OHIF 左侧选 **SEG** 系列，在视口内看到彩色 label 叠加（非仅 HUD）。
6. HUD 仍可显示 88 器官摘要（与 SEG 导出 12 个不矛盾）。

## 已知限制

| 项 | 说明 |
|----|------|
| 导出器官数 | 默认 12（按体素体积 Top-N），非全部 88 写入单个 SEG |
| highdicom | 未安装时 SEG 跳过，仅 HUD + annotation |
| OHIF 行为 | 需手动或习惯上切换到 SEG 系列；未做自动挂 SEG 到当前 CT 视口（P1） |
| LABELMAP | 单 SEG 多 segment；与多文件 88 器官 NIfTI 的完整归档仍可在 P1 扩展 |

## P0 / P1 / P2

- **P0**：WSL 安装 highdicom；跑一轮 job 确认 Orthanc 有 SEG
- **P1**：OHIF 自动关联 SEG→参考 CT；提高 `DICOM_SEG_MAX_SEGMENTS` 或分卷 SEG
- **P2**：患者端只读 SEG；科研导出