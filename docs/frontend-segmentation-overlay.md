# 前端 AI 分割显示链路（OHIF 适配）

## 排查结论（改造前）

| 项 | 结论 |
|----|------|
| `ohifBridge.sendToOhif` | 曾为 stub（仅 console）；现为 **postMessage** |
| AI 完成后 | 仅 `loadAnnotations()` + JSON 编辑器；**无** OHIF 体素叠加 |
| `result_parser` overlay | **segments 摘要**（label/color/volume），非 DICOM SEG |
| `AnnotationPanel` | **textarea JSON**，无影像叠加 |

## 当前显示链路（双轨）

**主轨 — 路线 A DICOM SEG（切片内）**  
详见 [ohif-segmentation-display-plan.md](./ohif-segmentation-display-plan.md)

```
AI real → inference dicom_seg_export → Orthanc SEG
  → task.result.dicom_seg → reloadViewer()
  → OHIF 选 SEG 系列 → 标准分割层
```

**辅轨 — HUD 兜底**

```
pollAi → loadAnnotations() → viewerOverlay → ViewerOverlayHud + postMessage
```

## 关键文件

| 文件 | 作用 |
|------|------|
| `frontend/src/clinical/segmentationOverlayAdapter.ts` | `medimg.viewer.overlay.v1` |
| `frontend/src/clinical/ohifBridge.ts` | postMessage 出站/入站 |
| `frontend/src/components/clinical/OhifIframeShell.vue` | HUD + 推送 overlay |
| `frontend/src/components/clinical/ViewerOverlayHud.vue` | 彩色图例 + 体积 |
| `frontend/public/medimg-ohif-bridge.js` | OHIF 页内监听（需注入才生效） |
| `useClinicalWorkbench.ts` | `viewerOverlay`、`highlightAiOverlay` |

## 验收步骤（可见路径）

1. 打开 `http://127.0.0.1:3000/clinical/workbench?studyUID=<已有 CT study>`
2. 等待 OHIF 加载
3. 点击 **AI 分割**，等待 completed
4. **期望**：阅片区 **右上角** 出现「AI 分割叠加」面板，`totalsegmentator` 徽章，多条器官色块与 mL 体积；完成瞬间面板边框高亮约 2 分钟
5. 标注区 JSON 中应含 `segments` 数组（与 HUD 一致）

## 方案性质（局限）

- **当前**：**临时图例叠加（HUD + postMessage 载荷）**，不是 OHIF 内置 segmentation 渲染
- **标准路线（后续）**：将 NIfTI/DICOM SEG 注册为 OHIF SEG 数据源或自定义 extension，在切片上绘制 mask

OHIF 与平台为 **跨源**（3000 嵌 3003）时，iframe 内脚本无法由平台直接注入；**以父页面 HUD 为权威可见路径**。若将 `medimg-ohif-bridge.js` 写入 OHIF 静态资源，可同步 `window.__medimgOverlay` 供扩展读取。