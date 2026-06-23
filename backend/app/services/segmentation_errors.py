"""Segmentation error taxonomy for clinical AI jobs."""

from __future__ import annotations

import json
import re
from typing import Any

ERROR_KINDS = frozenset(
    {
        "service_unavailable",
        "cli_missing",
        "orthanc_fetch_failed",
        "model_execution_failed",
        "invalid_response",
        "stub_degraded",
        "unknown",
    }
)

USER_MESSAGES: dict[str, str] = {
    "service_unavailable": "分割推理服务未启动或无法连接，请先启动 inference（端口 8005）。",
    "cli_missing": "TotalSegmentator 命令不可用，请检查 WSL 虚拟环境。",
    "orthanc_fetch_failed": "从 Orthanc 拉取影像失败，请确认 study/series 存在且 Orthanc 正常。",
    "model_execution_failed": "模型推理执行失败或超时，请查看 inference 日志。",
    "invalid_response": "推理服务返回格式无效，缺少 overlay 或 metrics。",
    "stub_degraded": "严格模式下不应使用 stub 结果，请检查 inference 配置。",
    "unknown": "AI 分割失败，请查看详情或联系管理员。",
}


class SegmentationError(Exception):
    def __init__(self, message: str, error_kind: str = "unknown", *, detail: str | None = None):
        super().__init__(message)
        self.error_kind = error_kind if error_kind in ERROR_KINDS else "unknown"
        self.detail = detail or message

    def to_dict(self) -> dict[str, str]:
        return {
            "error_kind": self.error_kind,
            "error_message": str(self),
            "user_message": USER_MESSAGES.get(self.error_kind, USER_MESSAGES["unknown"]),
        }


def classify_inference_http(status_code: int, body_text: str) -> str:
    text = body_text.lower()
    if status_code == 503 or status_code == 502:
        return "service_unavailable"
    try:
        data = json.loads(body_text)
        if isinstance(data, dict):
            detail = data.get("detail")
            if isinstance(detail, dict) and detail.get("error_kind"):
                return str(detail["error_kind"])
            if isinstance(detail, str):
                return classify_message(detail)
    except json.JSONDecodeError:
        pass
    return classify_message(text)


def classify_message(message: str) -> str:
    m = message.lower()
    if any(x in m for x in ("connection failed", "connecterror", "10061", "refused", "unreachable")):
        return "service_unavailable"
    if any(x in m for x in ("cli failed", "returncode", "code 1", "code 2", "timeout", "timed out", "traceback")):
        return "model_execution_failed"
    if any(x in m for x in ("enoent", "no such file", "not found")) and "totalsegmentator" in m:
        return "cli_missing"
    if any(x in m for x in ("orthanc", "no study", "no series")):
        return "orthanc_fetch_failed"
    if any(x in m for x in ("missing overlay", "missing metrics", "invalid response", "not a json")):
        return "invalid_response"
    return "unknown"


def parse_stored_error(error_message: str | None, result: dict[str, Any] | None) -> dict[str, str | None]:
    if isinstance(result, dict) and result.get("error_kind"):
        kind = str(result["error_kind"])
        return {
            "error_kind": kind,
            "user_message": USER_MESSAGES.get(kind, USER_MESSAGES["unknown"]),
        }
    if error_message:
        match = re.match(r"^\[(\w+)\]\s", error_message)
        if match and match.group(1) in ERROR_KINDS:
            kind = match.group(1)
            return {"error_kind": kind, "user_message": USER_MESSAGES.get(kind, USER_MESSAGES["unknown"])}
    return {"error_kind": None, "user_message": None}
