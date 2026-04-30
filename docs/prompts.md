Below are **20 production-grade prompts** you can give your coding AI **one by one**. Do not paste all at once. That would be stupid. Use them in order.

---

# 1. Backend PRD Prompt

```text
You are a senior product manager and backend architect.

Create a complete PRD for Zentrik API, a production-grade FastAPI backend for an AI-powered WhatsApp automation SaaS.

The system allows businesses to register, create workspaces, connect WhatsApp via Meta embedded signup, configure AI agents, store business knowledge, receive WhatsApp messages, generate AI replies, apply guardrails, store conversations, support human handoff, track usage, and later support billing and analytics.

Include:
- problem statement
- target users
- product goals
- non-goals
- MVP scope
- future scope
- user flows
- backend responsibilities
- modules
- success criteria
- risks
- phased roadmap

Write it as a practical engineering document, not marketing fluff.
```

---

# 2. System Design Prompt

```text
You are a principal backend architect.

Create a full System Design Document for Zentrik API.

Tech stack:
- FastAPI
- PostgreSQL
- SQLAlchemy 2.0 async
- Alembic
- Redis
- Celery or Dramatiq
- JWT auth
- Meta WhatsApp Cloud API
- OpenAI or LLM provider
- Stripe later

Include:
- high-level architecture
- module boundaries
- request flow
- webhook flow
- auth flow
- WhatsApp onboarding flow
- AI reply pipeline
- memory/context pipeline
- database architecture
- background task architecture
- security model
- scaling strategy
- failure handling
- observability
```

---

# 3. Enterprise Folder Structure Prompt

```text
You are a senior FastAPI architect.

Design a production-grade enterprise folder structure for a separate backend repo named zentrik-api.

Use modular monolith architecture.

Modules required:
- iam
- tenants
- onboarding
- channels/whatsapp
- agents
- knowledge
- inbox
- customers
- billing
- analytics
- audit

Each module should follow:
- api
- application
- domain
- infrastructure
- tests

Also include:
- shared/kernel
- shared/db
- shared/api
- shared/cache
- shared/tasks
- shared/clients
- shared/utils
- bootstrap
- alembic
- docs
- ops

Return the exact folder tree and explain the responsibility of each major folder.
```

---

# 4. Phase Roadmap Prompt

```text
You are a senior technical product lead.

Create a complete A-Z phased build roadmap for Zentrik API.

Each phase must include:
- goal
- modules involved
- files to create
- database tables needed
- endpoints to build
- business rules
- tests required
- definition of done

Start with:
A. project foundation
B. register/login/auth
C. workspace/tenant management
D. Meta onboarding state machine
E. WhatsApp integration
F. conversations/messages
G. knowledge base
H. agent configuration
I. prompt engine
J. AI reply generation
K. guardrails
L. full auto-reply pipeline
M. customer memory
N. inbox
O. background jobs
P. billing
Q. usage limits
R. analytics
S. audit logs
T. roles/permissions
U. media support
V. WhatsApp templates
W. hardening
X. testing
Y. documentation
Z. launch readiness
```

---

# 5. Project Setup Prompt

```text
You are a senior Python backend engineer.

Generate the initial production setup for zentrik-api using FastAPI.

Create:
- pyproject.toml
- .env.example
- README.md
- app/main.py
- app/bootstrap/app_factory.py
- app/bootstrap/routing.py
- app/bootstrap/middleware.py
- app/bootstrap/exception_handlers.py
- app/bootstrap/lifespan.py
- app/shared/kernel/config.py
- app/shared/kernel/logging.py
- app/shared/kernel/exceptions.py
- app/shared/api/errors.py
- app/modules/health/api/router.py

Requirements:
- Pydantic settings
- structured app creation
- /health endpoint
- API prefix /api/v1
- clean imports
- production-ready style
- no placeholder nonsense
```

---

# 6. Database Setup Prompt

```text
You are a senior backend engineer.

Implement async PostgreSQL database setup for Zentrik API.

Use:
- SQLAlchemy 2.0 async
- asyncpg
- Alembic
- PostgreSQL UUID primary keys
- timezone-aware timestamps

Create:
- app/shared/db/base.py
- app/shared/db/session.py
- app/shared/db/models.py
- app/shared/db/unit_of_work.py
- alembic/env.py
- alembic.ini

Requirements:
- AsyncSession dependency
- Base model mixin with id, created_at, updated_at
- safe session lifecycle
- migration-ready setup
- clean production patterns
```

---

# 7. Auth Module Prompt

```text
You are a senior backend engineer.

Build the IAM/auth module for Zentrik API.

Implement:
- user registration
- user login
- JWT access token
- refresh token
- password hashing
- current user endpoint
- duplicate email validation
- inactive user handling

Files:
- modules/iam/api/router.py
- modules/iam/api/schemas.py
- modules/iam/application/commands/register_user.py
- modules/iam/application/commands/login_user.py
- modules/iam/application/queries/get_current_user.py
- modules/iam/application/services/auth_app_service.py
- modules/iam/application/services/token_service.py
- modules/iam/domain/entities.py
- modules/iam/domain/repository.py
- modules/iam/domain/policies.py
- modules/iam/infrastructure/models.py
- modules/iam/infrastructure/repository.py
- modules/iam/infrastructure/password_hasher.py

Endpoints:
- POST /api/v1/auth/register
- POST /api/v1/auth/login
- POST /api/v1/auth/refresh
- GET /api/v1/auth/me

Use production-grade validation and error handling.
```

---

# 8. Workspace/Tenant Prompt

```text
You are a senior SaaS backend architect.

Build the tenants/workspaces module for Zentrik API.

A user can create and manage a workspace. Every future resource belongs to a workspace.

Implement:
- workspace model
- workspace owner relation
- create workspace
- get current user's workspace
- update workspace
- workspace status
- ownership checks

Endpoints:
- POST /api/v1/workspaces
- GET /api/v1/workspaces/me
- PATCH /api/v1/workspaces/{workspace_id}

Include:
- schemas
- service
- repository
- domain policies
- migration
- tests

Use clean multi-tenant patterns.
```

---

# 9. Meta Onboarding Prompt

```text
You are a senior backend engineer experienced with Meta WhatsApp Business Platform.

Build the onboarding module for Zentrik API.

The user starts Meta embedded signup from the frontend. Backend must track onboarding state and store results.

Implement:
- onboarding session model
- onboarding state machine
- start onboarding endpoint
- complete onboarding endpoint
- status endpoint
- state token validation
- workspace association
- error handling

States:
- draft
- started
- meta_connected
- number_linked
- webhook_subscribed
- completed
- failed

Endpoints:
- POST /api/v1/onboarding/start
- POST /api/v1/onboarding/callback
- GET /api/v1/onboarding/status

Do not fake Meta logic. Isolate Meta calls behind meta_gateway.py so real API integration can be added safely.
```

---

# 10. WhatsApp Channel Prompt

```text
You are a senior backend engineer.

Build the WhatsApp channel module for Zentrik API.

Implement:
- webhook verification endpoint
- webhook receive endpoint
- WhatsApp integration model
- connected phone number storage
- inbound payload parser
- outbound text message sender
- Meta API gateway abstraction
- message status update handler
- idempotency for webhook events

Endpoints:
- GET /api/v1/channels/whatsapp/webhook
- POST /api/v1/channels/whatsapp/webhook
- POST /api/v1/channels/whatsapp/send

Requirements:
- verify webhook token
- parse inbound messages safely
- store raw payload for debugging
- never block webhook with slow AI calls
- return fast responses
```

---

# 11. Conversation + Message Prompt

```text
You are a senior backend engineer.

Build conversation and message persistence for Zentrik API.

Implement:
- conversation model
- message model
- get-or-create conversation by workspace + customer phone
- store inbound messages
- store outbound messages
- conversation status
- bot_paused flag
- last_message_at
- message direction
- raw_payload storage

Statuses:
- open
- bot_active
- needs_human
- closed

Create inbox query endpoints:
- GET /api/v1/inbox/conversations
- GET /api/v1/inbox/conversations/{conversation_id}
- GET /api/v1/inbox/conversations/{conversation_id}/messages

Include repositories, services, schemas, migrations, and tests.
```

---

# 12. Knowledge Base Prompt

```text
You are a senior backend engineer.

Build the knowledge module for Zentrik API.

Businesses store approved knowledge used by the AI agent.

Implement:
- knowledge item model
- create item
- update item
- archive item
- list active items
- get relevant knowledge basic version

Knowledge types:
- faq
- policy
- service
- pricing
- hours
- contact
- general

Endpoints:
- POST /api/v1/knowledge
- GET /api/v1/knowledge
- PATCH /api/v1/knowledge/{knowledge_id}
- DELETE /api/v1/knowledge/{knowledge_id}

Rules:
- all knowledge belongs to workspace
- archived knowledge is excluded from AI context
- do not use vector search yet unless clearly isolated for later
```

---

# 13. Agent Configuration Prompt

```text
You are a senior AI SaaS backend engineer.

Build the agents module for Zentrik API.

Each workspace can configure an AI agent.

Implement:
- agent model
- create agent
- update agent
- enable/disable agent
- tone
- business description
- fallback message
- handoff message
- escalation keywords
- business hours
- response style
- allowed topics
- blocked topics

Endpoints:
- POST /api/v1/agents
- GET /api/v1/agents
- GET /api/v1/agents/{agent_id}
- PATCH /api/v1/agents/{agent_id}

Rules:
- one default agent per workspace for v1
- agent must not exist without workspace
- auto_reply_enabled controls automation
```

---

# 14. Prompt Engine Prompt

```text
You are a senior AI systems engineer.

Build the prompt engine for Zentrik API.

Create:
- app/prompts/system.md
- app/prompts/rules.md
- app/prompts/fallback.md
- app/prompts/handoff.md
- modules/agents/infrastructure/prompt_loader.py
- modules/agents/application/services/prompt_builder.py
- modules/agents/application/services/memory_builder.py

The prompt builder must combine:
- system instructions
- safety rules
- agent configuration
- relevant business knowledge
- customer profile
- conversation summary
- recent messages
- current customer message

Requirements:
- deterministic structure
- short WhatsApp-style response rules
- fallback if insufficient context
- token/context length control
- no uncontrolled memory.md file
```

---

# 15. LLM Reply Generation Prompt

```text
You are a senior backend engineer integrating LLMs in production.

Build the AI response generation layer for Zentrik API.

Implement:
- shared/clients/llm_client.py
- modules/agents/infrastructure/llm_gateway.py
- modules/agents/application/services/response_generator.py

Requirements:
- provider abstraction
- timeout handling
- retry policy
- structured result object
- token usage capture
- error handling
- safe fallback on failure
- no direct LLM calls from routers
- no business logic inside client

The output should include:
- reply_text
- confidence
- should_escalate
- reason
- token_usage
```

---

# 16. Guardrails Prompt

```text
You are a senior AI safety engineer.

Build the guardrail engine for Zentrik API.

The AI must not:
- invent prices
- invent business policies
- invent availability
- give unsupported medical/legal/financial advice
- answer outside the configured business scope
- ignore customer requests for a human

Implement:
- guardrail_engine.py
- escalation_engine.py
- fallback handling
- blocked topic detection
- escalation keyword detection
- low-confidence handling

Guardrail result should include:
- allowed
- final_reply
- action: send_reply | fallback | handoff | ignore
- reason

Add tests for risky examples.
```

---

# 17. Full Auto-Reply Pipeline Prompt

```text
You are a senior backend engineer.

Build the complete inbound WhatsApp auto-reply pipeline for Zentrik API.

Flow:
1. webhook receives inbound WhatsApp message
2. verify and parse payload
3. identify WhatsApp integration
4. identify workspace
5. get or create customer profile
6. get or create conversation
7. store inbound message
8. check bot enabled
9. check conversation not paused
10. load agent config
11. load relevant knowledge
12. build prompt
13. generate AI reply
14. apply guardrails
15. send outbound WhatsApp message
16. store outbound message
17. update conversation
18. record usage

Requirements:
- webhook response must be fast
- use background task for slow processing if needed
- idempotency for duplicate webhook events
- clean error handling
- audit important failures
```

---

# 18. Customer Memory Prompt

```text
You are a senior AI product engineer.

Build controlled customer memory for Zentrik API.

Implement:
- customer profile model
- conversation summary model
- update customer profile service
- summarize conversation service
- memory builder integration with prompt engine

Memory must be structured and auditable.

Store:
- customer phone
- display name
- preferred language
- notes_summary
- last_intent
- last_seen_at
- escalation history flag

Rules:
- do not let the AI freely rewrite business knowledge
- do not store random chat noise
- only persist useful stable customer context
```

---

# 19. Billing + Usage Prompt

```text
You are a senior SaaS backend engineer.

Build billing and usage foundations for Zentrik API.

Implement:
- subscription model
- plan model
- usage record model
- Stripe customer id
- Stripe subscription id
- subscription status
- monthly usage counters
- plan limits
- usage enforcement

Track:
- inbound messages
- outbound messages
- AI replies
- conversations
- token usage

Endpoints:
- POST /api/v1/billing/checkout
- POST /api/v1/billing/webhook
- GET /api/v1/billing/subscription
- GET /api/v1/usage/current

Rules:
- billing belongs to workspace
- webhook signature verification required
- no frontend assumptions
```

---

# 20. Testing + Production Hardening Prompt

```text
You are a senior backend quality engineer.

Create a complete testing and production hardening plan for Zentrik API.

Include:
- unit tests
- service tests
- repository tests
- integration tests
- webhook payload tests
- auth tests
- tenant isolation tests
- AI guardrail tests
- end-to-end message pipeline tests

Also implement production hardening:
- idempotency
- rate limiting
- request correlation IDs
- structured logging
- error responses
- retry policies
- DB indexes
- OpenAPI cleanup
- CI pipeline
- Docker setup
- staging deployment checklist

Return:
- folder test structure
- exact test cases
- commands to run tests
- definition of production ready
```

---

Use these like a weapon:

1. Paste **Prompt 1**
2. Review output
3. Save the doc
4. Paste **Prompt 2**
5. Continue

Do **not** let AI generate random code before the documents and architecture are locked. That’s how you get garbage with confidence.
