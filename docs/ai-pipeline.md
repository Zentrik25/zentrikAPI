# AI Reply Pipeline

> Detailed AI pipeline architecture. Not auto-loaded. Read on demand.

## Pipeline Stages

```
1. INBOUND MESSAGE
   WhatsApp webhook → parse message → determine type → extract text

2. CUSTOMER CONTEXT
   Look up customer by phone_number + tenant_id
   Load last 10 messages for conversation history
   Load customer attributes

3. KNOWLEDGE RETRIEVAL (RAG)
   Generate embedding for customer message
   Cosine similarity search against knowledge_entries.embedding
   Return top-5 relevant chunks

4. PROMPT ASSEMBLY
   Template: system_prompt + knowledge_chunks + guardrails + history + customer_context + current_message
   Token budget: system (500) + knowledge (1000) + history (2000) + customer (200) + message (300) = ~4000 tokens

5. LLM CALL
   Provider: OpenAI gpt-4o-mini (default) or Anthropic Claude
   Temperature: agent setting (default 0.3)
   Max tokens: agent setting (default 1024)
   Timeout: 15s

6. GUARDRAIL CHECK
   Run response through guardrail checks
   See docs/guardrails.md

7. RESPONSE ROUTING
   If guardrails pass → queue outbound WhatsApp send
   If guardrails fail → flag for human review (inbox)
   If confidence low → flag for human review

8. POST-PROCESSING
   Store reply in whatsapp_messages
   Update conversation history
   Update customer last_contacted_at
   Emit audit event
```

## LLM Provider Strategy

| Scenario | Provider | Model | Reason |
|----------|----------|-------|--------|
| Default | OpenAI | gpt-4o-mini | Fast, cheap, good enough |
| Complex query detected | OpenAI | gpt-4o | Better reasoning |
| Long conversations | Anthropic | Claude Sonnet 4.6 | Better context handling |
| Tenant preference | Configurable per agent | — | Tenant choice |

## Fallback Strategy

1. Primary model fails → retry once (different model)
2. Both fail → respond with pre-configured fallback message
3. All fail → flag for human review

## Performance Targets

- Webhook response: < 2 seconds (200 response, processing async)
- AI reply generation: < 10 seconds (P95)
- End-to-end customer wait: < 15 seconds P95

## Cost Optimization

- Cache common question embeddings (Redis, TTL 1h)
- Batch knowledge embedding generation
- Use gpt-4o-mini for simple classification tasks
- Monitor token usage per tenant for billing

## Config

- `LLM_PROVIDER`: openai | anthropic
- `OPENAI_API_KEY`: OpenAI API key
- `ANTHROPIC_API_KEY`: Anthropic API key
- `LLM_DEFAULT_MODEL`: gpt-4o-mini
- `LLM_REQUEST_TIMEOUT`: 15 (seconds)
- `LLM_MAX_RETRIES`: 1
