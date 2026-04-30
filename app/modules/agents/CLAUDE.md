# Agents Module

AI agent configuration: personality, system prompts, model selection, temperature, reply behavior, working hours, auto-reply toggle.

## Boundaries

- Owns: `agents` table, `agent_settings` table
- Does NOT own: LLM API calls (→ shared/clients), knowledge retrieval (→ knowledge), message sending (→ channels/whatsapp)
- Depends on: tenants module, shared/clients/openai.py (or anthropic)

## Files to Inspect First

1. `app/modules/agents/api/router.py`
2. `app/modules/agents/api/schemas.py`
3. `app/modules/agents/domain/models.py` — Agent, AgentSettings ORM
4. `app/modules/agents/domain/services.py` — prompt assembly, guardrail routing
5. `app/modules/agents/application/reply_service.py` — orchestrate full reply pipeline
6. `app/modules/agents/infrastructure/repository.py`

## Local Rules

- Each tenant has ONE active agent configuration.
- System prompt template: `{personality} + {knowledge_context} + {guardrails} + {conversation_history}`
- Agent settings: model name, temperature (0.0–1.0), max_tokens, working_hours (optional).
- Auto-reply can be toggled per-agent.

## Test Commands

```bash
pytest app/modules/agents/tests/ -v
pytest --cov=app/modules/agents --cov-report=term
```

## Do Not Touch

- Knowledge base CRUD — knowledge module
- Actual LLM HTTP calls — shared/clients
- WhatsApp message sending — channels module
