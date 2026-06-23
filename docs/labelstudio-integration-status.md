# LabelStudio 集成状态

## 流程

`AI 分割 → prelabel → launch → (task payload / API) → 人工修正 → webhook/import → annotation version`

## API

| 接口 | 说明 |
|------|------|
| `POST /api/clinical/annotation-external/launch` | 创建 session，解析 prelabel，生成 task payload，可选调 LS 创建任务 |
| `POST /api/clinical/annotation-external/import` | 手动回传（`session_id` + `payload`） |
| `POST /api/clinical/annotation-external/webhook/labelstudio` | 自动回传（`medimg_session` 或 `session_id`） |
| `GET /api/clinical/annotation-external/latest-session` | 工作台展示最近会话 |

## 配置

```env
LABEL_STUDIO_URL=http://127.0.0.1:8080
LABEL_STUDIO_API_TOKEN=
LABEL_STUDIO_PROJECT_ID=
LABEL_STUDIO_TASK_API_PATH=/api/tasks
LABEL_STUDIO_WEBHOOK_SECRET=optional
VITE_LABELSTUDIO_URL=...   # 前端打开按钮
```

- **API 模式**：`URL` + `TOKEN` + `PROJECT_ID` 齐全时尝试 `create_task`
- **降级模式**：仅生成 `medimg.labelstudio.task.v1` + 存 session + 上下文 URL（`launch_mode=degraded`）

## Payload 约定

- **Prelabel**：`medimg.labelstudio.prelabel.v1` → task `predictions`
- **Import**：`medimg.labelstudio.v1` 的 `results` / `annotations` → 平台 `regions`
- **Task**：`platform_context_to_labelstudio_task_payload()` in `labelstudio_payload_adapter.py`

## Webhook 示例

```bash
curl -X POST http://127.0.0.1:8002/api/clinical/annotation-external/webhook/labelstudio \
  -H "Content-Type: application/json" \
  -d '{
    "medimg_session": 1,
    "secret": "your-webhook-secret",
    "payload": {
      "format": "medimg.labelstudio.v1",
      "results": [{"label": "lesion", "type": "region", "value": {}}]
    }
  }'
```

## 验证

`python scripts/verify-labelstudio-roundtrip.py --base http://127.0.0.1:8002 --studyUID <uid>`