"""LLM report draft generation — OpenAI-compatible / Qwen; degrades to rules."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是医学影像报告辅助撰写系统。你只能根据用户提供的结构化 JSON 输入撰写报告草稿。

硬性规则：
1. 不得臆造输入中未出现的病灶、部位、诊断、分期或数值。
2. 若某字段缺失，写「未提供」或「请结合影像判读」，不要编造。
3. 输出必须是 JSON 对象，包含：
   - sections: { clinical_info, exam_info, findings, impression, recommendation }
   - html: 完整 HTML 字符串（与 sections 一致）
4. findings（影像所见）：优先引用 annotation_summary、annotation_versions、lesion_metrics；区分纯 AI 与修订/imported 标注时要在文字中体现来源层级。
5. impression（结论/建议部分）：审慎语气；明确这是辅助草稿，需医师复核，不是最终诊断。
6. recommendation：处置建议保持通用、不替代临床决策。

在 sections 中可附加 disclaimer: "本报告为 AI 辅助草稿，须经有资质医师审核后方可作为正式报告。"""


def _compact_structured_input(structured_input: dict[str, Any]) -> dict[str, Any]:
    """Strip bulky fields — never send raw masks or full geometry to LLM."""
    out = {
        "patient": structured_input.get("patient"),
        "study": structured_input.get("study"),
        "lesion_metrics": structured_input.get("lesion_metrics"),
        "selected_annotation_version_ids": structured_input.get("selected_annotation_version_ids"),
        "annotation_sources": structured_input.get("annotation_sources"),
        "annotation_summary": structured_input.get("annotation_summary"),
        "annotation_basis_note": structured_input.get("annotation_basis_note"),
        "has_imported_annotation": structured_input.get("has_imported_annotation"),
        "has_ai_corrected_annotation": structured_input.get("has_ai_corrected_annotation"),
        "primary_annotation_source": structured_input.get("primary_annotation_source"),
        "is_revision_based": structured_input.get("is_revision_based"),
    }
    av = structured_input.get("annotation_versions")
    if isinstance(av, list):
        slim = []
        for v in av[:10]:
            if not isinstance(v, dict):
                continue
            slim.append(
                {
                    "annotation_version_id": v.get("annotation_version_id"),
                    "source": v.get("source"),
                    "version_number": v.get("version_number"),
                    "summary": v.get("summary"),
                    "metrics": v.get("metrics"),
                }
            )
        out["annotation_versions"] = slim
    return out


def _sections_from_plain_text(content: str, template_code: str, meta: dict) -> dict[str, Any]:
    """Safe fallback when model returns non-JSON."""
    sections = {
        "clinical_info": "见结构化输入",
        "exam_info": "见结构化输入",
        "findings": content[:8000],
        "impression": "【辅助草稿】请医师结合影像复核上述内容，本段非最终诊断。",
        "recommendation": "建议临床科室结合病史与影像综合处置。",
        "template_code": template_code,
        "generator": "llm",
        "report_generation_mode": "llm",
        "llm_parse_fallback": True,
        **meta,
        "disclaimer": "本报告为 AI 辅助草稿，须经有资质医师审核后方可作为正式报告。",
    }
    html = (
        "<h1>影像诊断报告（AI 辅助草稿）</h1>"
        f"<p><em>{sections['disclaimer']}</em></p>"
        f"<h2>影像所见</h2><p>{sections['findings'].replace(chr(10), '<br/>')}</p>"
        f"<h2>结论</h2><p>{sections['impression']}</p>"
        f"<h2>建议</h2><p>{sections['recommendation']}</p>"
    )
    return {"sections": sections, "html": html}


def _parse_llm_json(content: str) -> dict[str, Any] | None:
    text = content.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        text = "\n".join(lines)
    # try extract first JSON object
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        text = m.group(0)
    try:
        data = json.loads(text)
        if isinstance(data, dict) and "sections" in data and "html" in data:
            return data
    except json.JSONDecodeError:
        pass
    return None


PROVIDER_DEFAULTS: dict[str, dict[str, str]] = {
    "qwen": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "dashscope": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "anthropic": {
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-3-5-sonnet-20241022",
    },
}


def resolve_llm_config() -> dict[str, str | None]:
    """Unified config: LLM_* with REPORT_LLM_* fallback; provider presets for Qwen/OpenAI."""
    s = get_settings()
    provider = (s.llm_provider or "").strip().lower()
    api_key = (s.llm_api_key or s.report_llm_api_key or "").strip()
    base = (s.llm_base_url or s.report_llm_url or "").strip().rstrip("/")
    model = (s.llm_model or "").strip()

    preset = PROVIDER_DEFAULTS.get(provider) if provider else None
    if preset:
        if not base:
            base = preset["base_url"]
        if not model:
            model = preset["model"]
    if not model:
        model = "qwen-plus"

    # Anthropic uses different API path — still OpenAI-compatible gateways preferred for reports
    chat_style = "openai_chat"
    if provider == "anthropic" and base and "anthropic.com" in base:
        chat_style = "anthropic_messages"

    return {
        "provider": provider or ("openai_compatible" if base else ""),
        "api_key": api_key or None,
        "base_url": base or None,
        "model": model,
        "chat_style": chat_style,
    }


def llm_config_status() -> dict[str, Any]:
    """For scripts/docs: whether LLM would be attempted."""
    cfg = resolve_llm_config()
    missing: list[str] = []
    if not cfg.get("api_key"):
        missing.append("LLM_API_KEY or REPORT_LLM_API_KEY")
    if not cfg.get("base_url"):
        missing.append("LLM_BASE_URL or LLM_PROVIDER=qwen|openai")
    ready = bool(cfg.get("api_key") and cfg.get("base_url"))
    return {
        "llm_ready": ready,
        "provider": cfg.get("provider"),
        "model": cfg.get("model"),
        "base_url": cfg.get("base_url"),
        "missing": missing,
    }


def probe_llm_connectivity(timeout_sec: float = 15.0) -> dict[str, Any]:
    """Minimal chat call to verify credentials (scripts/verify-report-llm.py)."""
    status = llm_config_status()
    if not status["llm_ready"]:
        return {**status, "probe_ok": False, "error": "not_configured"}
    cfg = resolve_llm_config()
    base = str(cfg["base_url"])
    chat_url = base if "/chat/completions" in base else f"{base}/v1/chat/completions"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {cfg['api_key']}"}
    body = {
        "model": cfg["model"],
        "messages": [{"role": "user", "content": "reply with OK"}],
        "max_tokens": 8,
    }
    try:
        with httpx.Client(timeout=timeout_sec) as client:
            resp = client.post(chat_url, json=body, headers=headers)
        return {
            **status,
            "probe_ok": resp.status_code < 400,
            "http_status": resp.status_code,
            "error": None if resp.status_code < 400 else resp.text[:300],
        }
    except Exception as e:
        return {**status, "probe_ok": False, "error": str(e)[:300]}


def generate_with_llm(structured_input: dict[str, Any], template_code: str) -> dict[str, Any] | None:
    cfg = resolve_llm_config()
    provider = str(cfg["provider"] or "")
    api_key = cfg["api_key"]
    base = cfg["base_url"]
    model = str(cfg["model"])

    if provider in ("none", "off"):
        return None
    if not base and provider in PROVIDER_DEFAULTS:
        base = PROVIDER_DEFAULTS[provider]["base_url"]
    if not api_key:
        return None
    if not base:
        return None

    compact = _compact_structured_input(structured_input)
    user_msg = (
        f"模板代码: {template_code}\n"
        f"结构化输入:\n{json.dumps(compact, ensure_ascii=False, indent=2)}\n"
        '请严格输出 JSON：{"sections": {...}, "html": "..."}'
    )

    if not base:
        return None
    chat_url = base if "/chat/completions" in base else f"{base}/v1/chat/completions"

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.2,
    }

    meta = {
        "llm_provider": provider or "openai_compatible",
        "llm_model": model,
    }

    try:
        with httpx.Client(timeout=get_settings().report_llm_timeout_sec) as client:
            resp = client.post(chat_url, json=body, headers=headers)
        if resp.status_code >= 400:
            logger.warning("LLM HTTP %s: %s", resp.status_code, resp.text[:300])
            return None
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            return None
        content = choices[0].get("message", {}).get("content") or ""
        parsed = _parse_llm_json(content)
        if parsed:
            sections = parsed["sections"]
            if isinstance(sections, dict):
                sections.setdefault("disclaimer", "本报告为 AI 辅助草稿，须经有资质医师审核后方可作为正式报告。")
                sections["generator"] = "llm"
                sections["template_code"] = template_code
                sections["report_generation_mode"] = "llm"
                sections["llm_provider"] = meta["llm_provider"]
                sections["llm_model"] = meta["llm_model"]
            return {
                "sections": sections,
                "html": parsed["html"],
                "meta": {"mode": "llm", **meta},
            }
        return {
            **_sections_from_plain_text(content, template_code, meta),
            "meta": {"mode": "llm", "llm_parse_fallback": True, **meta},
        }
    except Exception as e:
        logger.warning("LLM report generation failed: %s", e)
        return None