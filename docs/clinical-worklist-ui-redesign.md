# 临床工作列表 — 工作站风格改版说明

> 路由：`/clinical/worklist` → `ClinicalWorklist.vue`  
> 参考：联影式「上列表 + 下三栏详情 + 底状态栏」高密度布局。

---

## 1. 修改文件清单

| 文件 | 变更 |
|------|------|
| `frontend/src/views/clinical/ClinicalWorklist.vue` | **新建** 四区工作站 UI |
| `frontend/src/composables/useClinicalWorklist.ts` | **新建** 列表/详情数据与交互（复用现有 API） |
| `frontend/src/router/index.ts` | worklist 指向新页面，标题「临床工作列表」 |
| `frontend/src/views/data/PatientsView.vue` | **保留**（未删除，可作简易列表回退） |

未改：`useClinicalWorkbench.ts`、backend clinical API、inference 链路。

---

## 2. 页面结构

| 区域 | 高度 | 内容 |
|------|------|------|
| 顶部全局栏 | ~5% | 标题、计数、搜索、快筛页签、操作钮、AI/角色/品牌 |
| 主列表 | ~50% | 模态筛选 + study 表（单击选中、双击进工作台） |
| 下部三栏 | ~40% | 左检查信息 25% / 中序列·AI·报告 50% / 右预览 25% |
| 底状态栏 | ~5% | Backend / Orthanc / Inference / 时间 |

---

## 3. 数据映射

| UI 字段 | 来源 | 说明 |
|---------|------|------|
| 患者/检查基础 | `GET /api/studies` | 真实 |
| 模态 | `modalities` 解析 → CT/MR | 真实 |
| 序列表 | `GET /api/studies/{uid}/series` | 真实 |
| AI 分析 | `fetchActiveAnnotationBundle` + `version.metrics` | 真实（需选中 study/series） |
| CT/MRI 样板标签 | 固定 Study UID 常量匹配 | 真实映射 #29 / #28 |
| AI/SEG 行标签（非样板） | 仅「待处理」 | 未接全量 task 列表 API |
| 年龄 | — | 未展示（birth_date 未算龄） |
| 归档状态 | 「在线」 | 占位 |
| 图像预览 | 占位 + 序列元数据 | 无 DICOM 缩略图 API |
| Inference 状态 | 直连 `8005/health` | 开发环境可能为「—」 |
| 导出摘要/标记优先 | disabled | 明确后续 |

---

## 4. 视觉与交互

- 深灰通栏 + 浅灰高密度表 + 低饱和青强调色（工作站风，非 SaaS 卡片）  
- 双击行 → `/clinical/workbench?studyUID=&seriesUID=`  
- 发起 AI：`total_organ`（CT）/ `mri_brain_flair_3d`（MR）  
- MRI 页内注明 PV/Otsu 非最终 nnU-Net  

---

## 5. 风险与后续

| 项 | 类型 |
|----|------|
| 全 study AI 状态列 | 需 segmentation job 列表 API |
| OHIF 缩略图 | 需 Orthanc/WADO 预览接口 |
| 「有报告」快筛 | 当前近似为样板 study |
| display_hints 横幅 | 在工作台已接；列表页可后续接最近 task |

访问：`http://127.0.0.1:3000/clinical/worklist`