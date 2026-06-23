# 分割 / 推理服务 `.env` 示例

## 开发联调（平台主链路不中断）

项目根 `.env`：

```env
SEGMENTATION_SERVICE_URL=http://127.0.0.1:8005
SEGMENTATION_SERVICE_TIMEOUT_SEC=600
SEGMENTATION_FALLBACK_STUB=true
```

推理服务（`inference-service` 或 compose `inference` 容器）：

```env
INFERENCE_MODE=mock
ALLOW_FALLBACK_TO_MOCK=true
ORTHANC_URL=http://127.0.0.1:8042
ORTHANC_USERNAME=orthanc
ORTHANC_PASSWORD=orthanc
TOTALS_SEGMENTATOR_BACKEND=cli
```

## 真实验收（WSL2 上跑 real）

平台（Windows 后端读根 `.env`）：

```env
SEGMENTATION_SERVICE_URL=http://127.0.0.1:8005
SEGMENTATION_SERVICE_TIMEOUT_SEC=600
SEGMENTATION_FALLBACK_STUB=false
```

WSL2 推理服务：

```env
INFERENCE_MODE=real
ALLOW_FALLBACK_TO_MOCK=false
ORTHANC_URL=http://127.0.0.1:8042
TOTALS_SEGMENTATOR_BACKEND=cli
TOTALS_SEGMENTATOR_CLI=TotalSegmentator
TOTALS_SEGMENTATOR_MODE=fast
TOTALS_SEGMENTATOR_TASK=total
```

## 自动回退（开发期 real 失败仍可用 mock）

```env
INFERENCE_MODE=auto
ALLOW_FALLBACK_TO_MOCK=true
SEGMENTATION_FALLBACK_STUB=true
```

响应 `metrics.source` 为 `mock` 且可能含 `fallback_reason`。

## 可选 Docker 跑 TotalSegmentator（Linux 节点）

```env
TOTALS_SEGMENTATOR_BACKEND=docker
TOTALS_SEGMENTATOR_IMAGE=wasserth/totalsegmentator:latest
```

Windows 上 Docker Hub 镜像拉取失败时，请改用 WSL2 + `cli` 后端。