# 分割链路：已知问题与排查

## 1. 任务 completed 但 `metrics.source=stub`

**现象**：平台 job 成功，但无真实 TotalSegmentator 结果。

**排查顺序**：

1. `GET /api/platform/config-snapshot` → `segmentation_fallback_stub` 是否为 **true**
2. `netstat -ano | findstr :8002` → 是否 **多个 PID** 监听（`--reload` 遗留）
3. backend 是否用 **`backend/.env` 或启动时 `$env:`** 覆盖；`get_settings()` 有 **lru_cache**，改文件不重启无效
4. `inference_adapter`：连接 8005 失败且 fallback=true 时会吞错返回 stub

**处理**：停干净 8002 相关 python/uvicorn，单进程 strict 重启（见 `recommended-startup-strict-real.md`）。

## 2. inference `/health` 显示 `allow_fallback_to_mock=true`

**现象**：根 `.env` 已写 false，health 仍为 true。

**原因**：WSL 内 **旧 uvicorn 进程** 未带新 export 启动。

**处理**：`pkill` 后按 strict export 重启；以 **/health 为准**，不以文件为准。

## 3. `8005` 由 `wslrelay.exe` 转发

正常。实际进程在 WSL：`ps -ef | grep uvicorn`。

## 4. Orthanc 选错 1-slice scout

inference `orthanc_client.py`：按 instance 数优先 + 描述过滤 scout/localizer。仍错时显式传 `series_instance_uid`。

## 5. Strict 下任务 failed

**预期行为**（非 stub 掩盖）。看 `error_message`、WSL `/tmp/inference-8005.log`、TotalSegmentator CLI 退出码。

## 6. 配置两套开关（勿混淆）

| 开关 | 作用域 |
|------|--------|
| `SEGMENTATION_FALLBACK_STUB` | **backend** 调 8005 失败是否 stub |
| `ALLOW_FALLBACK_TO_MOCK` | **inference** 仅 `INFERENCE_MODE=auto` 时 real 失败是否 mock |