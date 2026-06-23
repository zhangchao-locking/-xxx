# 报告 LLM 配置（千问 / OpenAI 兼容）

## 千问（推荐）

1. 在阿里云 DashScope 开通 API Key。
2. 在项目根 `.env` 写入：

```env
LLM_PROVIDER=qwen
LLM_API_KEY=sk-xxxxxxxx
# 可选，默认已内置兼容地址：
# LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
# LLM_MODEL=qwen-plus
REPORT_FALLBACK_RULES=true
```

3. 重启 backend（读取 `app/core/config.py`）。

## 兼容 OpenAI / 自建网关

```env
LLM_PROVIDER=openai
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
```

## 历史变量（仍支持）

- `REPORT_LLM_URL` → 等同 `LLM_BASE_URL`（若未设）
- `REPORT_LLM_API_KEY` → 等同 `LLM_API_KEY`

## 成功表现

- 生成报告后 `report_generation_mode=llm`
- `content` / `sections` 含 `llm_provider`、`llm_model`
- 正文含 disclaimer「辅助草稿」

## 未配置时

- `llm_config_status().llm_ready=false`
- 自动走 **template/rules**（`report_generation_mode=template`）
- 不报错、不影响保存/审核/PDF

## 验证

```bash
# 仅看配置
python scripts/verify-report-llm.py

# 探测网关（需 key）
python scripts/verify-report-llm.py --probe

# 对某 study 生成并看 mode
python scripts/verify-report-llm.py --studyUID <StudyInstanceUID>
```

## curl 最小探测（千问兼容）

```bash
curl -s https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions \
  -H "Authorization: Bearer $LLM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen-plus","messages":[{"role":"user","content":"OK"}],"max_tokens":5}'
```

## 输入约束

LLM 仅接收压缩后的 `structured_input`（无 mask/geometry），见 `report_llm_adapter._compact_structured_input`。