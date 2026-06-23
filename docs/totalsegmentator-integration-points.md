# 阶段 1：平台集成点（冻结）

## 外部契约（禁止变更）

| 组件 | 契约 |
|------|------|
| 推理服务 | `GET /health`、`POST /v1/segment` |
| 请求体 | `study_instance_uid`, `series_instance_uid`, `model_type`, `options` |
| 响应体 | `mask`, `overlay`, `metrics` |

平台 `inference_adapter._parse_service_response` 要求响应含 **`overlay`** 与 **`metrics`**。

## 代码核对结论（2026-03）

| 文件 | 已满足 | 需修正 | 风险点 |
|------|--------|--------|--------|
| `backend/app/services/inference_adapter.py` | ✅ POST `/v1/segment`、stub fallback、错误信息 | — | 服务失败且 `fallback_stub=false` 时任务失败（预期） |
| `backend/app/core/config.py` | ✅ url/timeout/fallback | — | 无 `INFERENCE_MODE`（属推理服务，正确） |
| `inference-service/main.py` | ✅ mock/real/auto、health 含 mode | — | `real` 失败且非 auto 时 500 |
| `inference-service/config.py` | ✅ 模式与 CLI/docker 配置 | — | compose 容器内 `cli` 通常不可用 |
| `inference-service/orthanc_client.py` | ✅ `/tools/find` + SeriesInstanceUID | — | Orthanc 无 CT 时用首序列 |
| `inference-service/segmentator.py` | ✅ cli / docker 可插拔 | — | Windows docker 镜像 403 |
| `inference-service/result_parser.py` | ✅ mock/real 字段对齐 | — | real 无 NIfTI 时占位 segment |
| `docker-compose.yml` | ✅ 轻量 inference、无 docker.sock | — | 容器默认 mock |
| `.env` | ✅ 开发 fallback=true | 验收时改 false | 与 compose 共用 |

## Backend silent stub 条件

`inference_adapter.run_segmentation_inference` 在以下情况返回 **stub**（`metrics.source=stub`），且任务仍可能 **completed**：

1. `segmentation_service_url` 为空 → 直接 stub  
2. 调用 `8005` 失败（连接/超时/非 2xx/响应缺字段）且 **`segmentation_fallback_stub=true`**

Strict real 验收必须 **`segmentation_fallback_stub=false`**，且运行中 `config-snapshot` 确认为 false。  
`get_settings()` 使用 `@lru_cache`：修改 `.env` 后必须**重启 backend 进程**，不能指望热更新。

Inference 侧 **`allow_fallback_to_mock`** 只影响 `INFERENCE_MODE=auto` 时 inference 是否回 mock；与 backend stub **不是同一开关**。

## 禁止乱动

- 前端：`useClinicalWorkbench.ts` 主流程、`clinicalApi` 签名
- 后端：clinical 路由契约；**不得**在 `backend` 内 subprocess TotalSegmentator
- 前端 **不得**直连 `8005`，只走后端 clinical API

## 允许改动范围

- `inference-service/*` 承接层
- `.env` / `docker-compose` 环境变量
- `inference_adapter.py` 仅增强错误与解析（契约不变）

配置示例：`docs/env-segmentation.examples.md`  
WSL2 真实环境：`docs/wsl2-totalsegmentator-deploy.md`