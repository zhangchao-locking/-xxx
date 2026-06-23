# 标注工具集成（Label Studio）

## 概述

科研端 PNG benchmark（如 Dataset #5）通过 **Label Studio** 完成 2D 分割标注闭环：

`数据集详情 → 发起标注任务 → Label Studio 工作区 → 回流 provenance`

临床端已有 `annotation_external_service`；科研端复用同一 Label Studio 客户端，独立入口 `source_page=research_dataset`。

## 启动 Label Studio

```powershell
cd F:\00\medical-imaging-platform
.\scripts\start-annotation-service.ps1
# 或
docker compose up -d label-studio
```

默认端口：**8080**

## 环境变量

`backend/.env`：

```env
LABEL_STUDIO_URL=http://127.0.0.1:8080
LABEL_STUDIO_API_TOKEN=<从 LS 账户设置获取>
LABEL_STUDIO_PROJECT_ID=<项目 ID>
LABEL_STUDIO_TASK_API_PATH=/api/tasks
LABEL_STUDIO_WEBHOOK_SECRET=optional
API_PUBLIC_URL=http://127.0.0.1:8002
```

`frontend/.env`：

```env
VITE_LABELSTUDIO_URL=http://127.0.0.1:8080
```

## API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/research/datasets/{id}/annotation/jobs` | 发起标注（首个 PNG 样本或指定 study UID） |
| GET | `/api/research/datasets/{id}/annotation/jobs` | 列出该数据集标注会话 |
| GET | `/api/research/annotation/jobs/{session_id}` | 查询状态 |
| POST | `/api/research/annotation/jobs/{session_id}/import` | 回流 provenance |
| GET | `/api/research/annotation/assets/datasets/{id}/samples/{uid}/image` | 供 LS 加载 PNG |

## 前端入口

- 科研端 → **数据集详情** → **进入标注 (Label Studio)**
- 自动打开 `launch_url`（若 LS 已配置）
- **回流 provenance** 按钮写入 `provenance_json.annotation_import_path`

## 回流格式

导入后 `research_dataset_member.provenance_json` 增加：

- `label_studio_session_id`
- `label_studio_imported_at`
- `annotation_import_path` → `data/annotation_exports/session_<id>/import_payload.json`
- `annotation_region_count`

## Dataset #5 验证

```powershell
# 需 backend 8002 + 科研 token
$body = '{}' | ConvertTo-Json
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8002/api/research/datasets/5/annotation/jobs" `
  -Headers @{ Authorization = "Bearer $token"; "Content-Type" = "application/json" } -Body $body
```

未配置 LS 时仍返回 `session_id` + degraded `launch_url`；配置 token/project 后可 `task_created=true`。

## 限制（本轮）

- 仅 PNG/JPG 2D；不做 DICOM 标注
- 导入为 platform payload + provenance 标记；复杂 brush mask 解码留 P1
- LS 需能访问 `API_PUBLIC_URL` 下的 image URL（本机开发用 127.0.0.1:8002）
