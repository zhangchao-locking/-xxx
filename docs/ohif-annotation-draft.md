# OHIF 标注草稿回流（预留）

## 入站事件

`medimg.ohif.v1.ANNOTATION_DRAFT`（父页面 `postMessage`）

```json
{
  "type": "medimg.ohif.v1.ANNOTATION_DRAFT",
  "studyUID": "1.2.3...",
  "seriesUID": "1.2.3....",
  "payload": {
    "tool": "Length",
    "label": "lesion",
    "geometry_summary": { "type": "line", "points": 2 }
  }
}
```

## 平台规范化

`medimg.ohif.annotation_draft.v1` — 见 `useOhifAnnotationDraft.ts`

## 保存为 annotation version（预留）

`buildSavePayload(annotationSetId)` → 可对接 `POST /annotation-sets/{id}/versions`，`source=manual`，`type=ohif_draft`。

## 验证（开发）

在浏览器控制台向工作台 iframe 父页模拟（需同源策略允许）：

```js
window.postMessage({
  type: 'medimg.ohif.v1.ANNOTATION_DRAFT',
  studyUID: '<current>',
  seriesUID: '<current>',
  payload: { tool: 'demo', label: 'test' }
}, '*')
```

工作台 `ohifDraft.draftCount` 应递增。