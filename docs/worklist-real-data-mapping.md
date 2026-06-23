# 临床工作列表 — 真实数据映射

> API：`GET /api/studies` → `WorklistService.list_studies()` + `worklist_enrichment`

---

## 1. 改造前字段来源（问题）

| 列 | 改造前 | 问题 |
|----|--------|------|
| AI 状态 | 前端 `isCtSample/isMriSample` 硬编码 | 非真实 job |
| 检查时间 | `study_date` 原始 DICOM 串 | 未格式化 |
| 患者编号/姓名/性别 | DB Patient（依赖同步） | 未统一展示性别 |
| 模态 | 前端 `parseModalities` | 与后端不一致 |
| 序列数 | 仅选中行 `seriesList.length` | 其他行显示 `—` |
| 报告状态 | 仅选中行 `listReports` | 列表假值 |
| 归档 | 写死「在线」 | 非真实 |

---

## 2. 改造后字段来源

| 列 | 主来源 | 说明 |
|----|--------|------|
| **patient_id** | DB `patient.patient_id` ← Orthanc `PatientID` | `OrthancSyncService` 同步 |
| **patient_name** | DB ← `PatientName` | `format_dicom_patient_name`（`^` → 空格） |
| **patient_sex_display** | DB ← `PatientSex` | `M/F/O` → 男/女/其他/未知 |
| **exam_time** | DB `study.study_date` | `YYYYMMDD` → `YYYY-MM-DD` |
| **study_description** | DB ← `StudyDescription` | 空则回退 **instance_count 最大** 的 `series_description` |
| **primary_modality** | DB `study.modalities` + **series.modality 聚合** | CT 优先于 MR |
| **series_count** | DB `COUNT(series)` | 与 `/api/studies/{uid}/series` 一致 |
| **ai_status** | **聚合** `task` + `annotation_set` + `result_json.metrics.dicom_seg_uploaded` | 见 `derive_ai_status` |
| **report_status** | **聚合** 最新 `report_document.status` | 草稿/已审核/无报告等 |
| **archive_status** | **简化真实** | `Orthanc在线`（在 worklist=已同步 DB）；`报告已归档` 若 `archived_at` |
| **check_status** | 固定 `已登记` | 无独立 RIS 状态时的占位 |

### Orthanc 桥接

- 键：`StudyInstanceUID`
- 路径：`POST /api/orthanc/sync` → `PatientMainDicomTags` / `MainDicomTags` / Series 写入 DB
- 列表 **不逐条调 Orthanc**（性能）；以 **同步后的 DB 为准**。同步后应与 Orthanc 一致。

### AI 状态枚举

`未发起` | `排队中` | `运行中` | `失败` | `已完成` | `已完成(有SEG)` | `已完成(有标注)` | `已完成(有SEG/标注)` | `有标注`

---

## 3. 对照验证（2026-06-21，backend 重启后）

### CT 样板 `…135426958.249`

| 字段 | API 返回值 | 平台对象 |
|------|------------|----------|
| patient_id | PID-0735956 | 同步自 DICOM |
| patient_name | ANONYMOUS | PatientName |
| patient_sex_display | 女 | PatientSex F |
| exam_time | 2026-04-06 | StudyDate |
| study_description | 肺动脉 CTA-… | StudyDescription |
| primary_modality | CT | series+modalities |
| series_count | **14** | DB series（含 SEG 系列） |
| ai_status | 已完成(有SEG/标注) | task #29 等 + annotation |
| latest_model_type | total_organ | segmentation task |

### MRI PV `…19081`

| 字段 | API 返回值 | 平台对象 |
|------|------------|----------|
| patient_id | PV-BRATS-001 | 合成 DICOM |
| patient_name | PV BraTS | PatientName 格式化 |
| primary_modality | MR | FLAIR + SEG |
| series_count | **3** | MR + SEG 等 |
| ai_status | 已完成(有SEG/标注) | task #28 |
| latest_model_type | mri_brain_flair_3d | |

---

## 4. 仍未完全真实的字段

| 字段 | 说明 |
|------|------|
| **check_status** | 无 RIS「到检/完成」接口，固定已登记 |
| **archive_status** | 非院内 PACS 归档；仅 Orthanc 在库 + 报告 archived_at |
| **StudyTime** | 未写入 DB，exam_time 暂无时分秒 |
| **age_display** | `compute_age_display(PatientBirthDate, StudyDate)`；匿名/空/非法 → `null`，前端显示 `—` |
| **patient_name** | 全 PN 组件空格连接（如 `PV BraTS Sample`）；Orthanc 匿名则显示 `ANONYMOUS` |
| **未同步 Orthanc 的 study** | 不会出现在列表 |

---

## 5. 相关文件

- `backend/app/services/worklist_service.py`
- `backend/app/services/worklist_enrichment.py`
- `backend/app/services/orthanc_sync_service.py`
- `frontend/src/composables/useClinicalWorklist.ts`
- `frontend/src/views/clinical/ClinicalWorklist.vue`