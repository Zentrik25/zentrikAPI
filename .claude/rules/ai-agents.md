# AI Agent Conventions

## LLM Providers

- OpenAI: GPT-4o, GPT-4o-mini (default)
- Anthropic: Claude Sonnet 4.6, Claude Opus 4.7 (optional)
- Client wrappers in `app/shared/clients/`

## Prompt Assembly

Order of context injection:
1. System prompt (agent personality + rules)
2. Business knowledge (RAG results from knowledge module)
3. Guardrails (content safety rules)
4. Conversation history (last N messages, max 4K tokens)
5. Customer context (name, attributes)
6. Current message

## Agent Settings

Per-agent configuration:
- `model`: str (e.g. "gpt-4o-mini")
- `temperature`: float (0.0–1.0, default 0.3)
- `max_tokens`: int (default 1024)
- `personality_prompt`: text
- `working_hours_start` / `working_hours_end`: time or null
- `auto_reply_enabled`: bool (default True)
- `handoff_keywords`: list[str] (trigger human handoff)

## Guardrails

Check before sending reply:
- No PII disclosure (credit cards, IDs)
- No harmful/illegal content
- No off-brand responses (competitor mentions)
- No hallucinated facts (flag low-confidence responses)
- Guardrail violations → flag for human review, don't auto-reply

## Reply Pipeline

```
Inbound message
  → Knowledge retrieval (RAG)
  → Prompt assembly
  → LLM call
  → Guardrail check
  → If passed: queue outbound send
  → If failed: flag for human review
  → Log conversation
  → Update customer memory
```

## Models to Favor

- Default: gpt-4o-mini (fast, cheap, good enough)
- Complex queries: Claude Sonnet 4.6
- Always allow tenant to choose model per agent
