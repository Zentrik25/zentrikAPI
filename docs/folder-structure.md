# Zentrik API — Enterprise Folder Structure

## Philosophy

**Modular monolith** — deploy as one process, structured as if it were microservices. Each module owns its data, exposes a well-defined interface, and communicates with other modules only through their public application services or shared kernel types. No cross-module imports of internal implementation details.

**DDD-lite per module**: `domain` (models, interfaces), `application` (use cases, services), `infrastructure` (ORM models, repo impls, external adapters), `api` (FastAPI routers, deps). This keeps each module independently testable and migration-ready if a module later needs to split into its own service.

## Root Tree

```
zentrik-api/
│
├── pyproject.toml
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── .env.example
├── .gitignore
├── README.md
│
├── alembic/
│   ├── env.py                          # Async Alembic env, imports Base from all modules
│   ├── script.py.mako
│   └── versions/                       # Migration files
│
├── bootstrap/
│   ├── __init__.py
│   ├── app_factory.py                  # create_app() — assembles FastAPI, middleware, routes
│   ├── lifespan.py                     # Startup/shutdown: DB ping, Redis ping, warm caches
│   ├── middleware.py                   # Register CORS, request ID, logging, rate-limit middleware
│   ├── exception_handlers.py           # Global exception → ORJSONResponse mapping
│   └── routing.py                      # Aggregates all module routers under /api/v1
│
├── shared/
│   ├── __init__.py
│   │
│   ├── kernel/
│   │   ├── __init__.py
│   │   ├── config.py                   # pydantic-settings: reads .env, frozen singleton
│   │   ├── constants.py                # APP_VERSION, magic strings
│   │   ├── enums.py                    # Environment, LogLevel, etc.
│   │   ├── exceptions.py              # Base AppException, DomainException, NotFoundException
│   │   ├── value_objects.py           # Email, PhoneNumber, Slug, Money, EntityId base classes
│   │   ├── domain_events.py           # Base DomainEvent, EventBus protocol
│   │   └── result.py                  # Result[T, E] monad for fallible operations
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py                     # DeclarativeBase (shared Base for all module models)
│   │   ├── session.py                  # create_async_engine, AsyncSessionFactory, get_db_session dep
│   │   ├── unit_of_work.py            # Async UnitOfWork context manager
│   │   ├── mixins.py                   # TimestampMixin, UUIDPKMixin, SoftDeleteMixin
│   │   └── types.py                    # Custom SQLAlchemy types (EncryptedString, SlugType, etc.)
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── responses.py               # success_response(), error_response(), paginated_response()
│   │   ├── errors.py                   # not_found_error(), conflict_error(), forbidden_error()
│   │   ├── deps.py                     # db_session_dep, get_current_user (stub), require_role (stub)
│   │   ├── pagination.py              # PageParams, CursorParams, PaginatedResult
│   │   ├── router.py                   # BaseAPIRouter with shared route config (prefix, tags, deps)
│   │   └── middleware/
│   │       ├── __init__.py
│   │       ├── request_id.py           # X-Request-ID header injection/generation
│   │       ├── request_logging.py      # structlog: method, path, status, duration
│   │       ├── rate_limit.py           # Redis sliding-window rate limiter
│   │       └── cors.py                 # CORS configuration wrapper
│   │
│   ├── cache/
│   │   ├── __init__.py
│   │   ├── client.py                   # Redis client factory, connection pool, health check
│   │   ├── decorators.py              # @cached(ttl=300), @cache_invalidate(pattern)
│   │   ├── keys.py                     # Cache key builders: user_key(id), workspace_config_key(id)
│   │   └── serializer.py              # orjson-based cache value serializer
│   │
│   ├── tasks/
│   │   ├── __init__.py
│   │   ├── broker.py                   # Dramatiq broker config, Redis connection, actor registry
│   │   ├── middleware.py              # Task middleware: logging, workspace context, Sentry
│   │   ├── actor.py                    # BaseActor with retry policy, timeout, error handling
│   │   └── scheduling.py              # Cron-style scheduled tasks (cleanup, billing sync, etc.)
│   │
│   ├── clients/
│   │   ├── __init__.py
│   │   ├── http_client.py             # httpx.AsyncClient factory with retry, timeout, circuit breaker
│   │   ├── rate_limiter.py            # Token-bucket rate limiter for outbound API calls
│   │   └── circuit_breaker.py         # CircuitBreaker: open → half-open → closed state machine
│   │
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── security.py                 # hash_password, verify_password, create_access_token, decode_token
│   │   ├── logging.py                  # structlog configuration, get_logger
│   │   ├── serialization.py           # orjson dumps/loads wrappers, datetime serialization
│   │   ├── crypto.py                   # AES-256-GCM encrypt/decrypt for secrets at rest
│   │   └── id_generator.py            # UUIDv7 generator (time-ordered, DB-index-friendly)
│   │
│   └── events/
│       ├── __init__.py
│       ├── bus.py                      # In-process event dispatcher (publish/subscribe)
│       └── types.py                    # Event type registry, handler protocol
│
├── modules/
│   │
│   ├── iam/                            # Identity & Access Management
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── auth_router.py          # POST /register, /login, /refresh, /logout, /forgot-password
│   │   │   ├── users_router.py         # GET/PATCH /users/me, admin user management
│   │   │   ├── roles_router.py         # Admin role CRUD (future: custom roles)
│   │   │   └── deps.py                 # get_current_user, require_permission, require_role
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py         # register(), login(), refresh_tokens(), logout()
│   │   │   ├── user_service.py         # get_user(), update_profile(), change_password()
│   │   │   ├── password_service.py     # hash_password(), verify_password(), check_password_policy()
│   │   │   ├── token_service.py        # issue_access_token(), issue_refresh_token(), revoke_token()
│   │   │   └── dto.py                  # RegisterDTO, LoginDTO, TokenPairDTO, UserDTO
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── user.py                 # User aggregate root
│   │   │   ├── refresh_token.py        # RefreshToken entity
│   │   │   ├── role.py                 # Role value object (OWNER, ADMIN, EDITOR, VIEWER)
│   │   │   ├── permission.py           # Permission enum
│   │   │   ├── events.py              # UserRegistered, UserLoggedIn, PasswordChanged, TokenRevoked
│   │   │   └── repository.py          # UserRepository protocol (abstract interface)
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: User, RefreshToken, RoleBinding
│   │   │   ├── user_repository.py     # UserRepository implementation
│   │   │   ├── token_repository.py    # RefreshToken CRUD
│   │   │   ├── password_hasher.py     # passlib bcrypt hasher
│   │   │   └── jwt_handler.py         # python-jose encode/decode, denylist check
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   ├── test_auth_service.py
│   │       │   ├── test_token_service.py
│   │       │   └── test_password_service.py
│   │       └── integration/
│   │           ├── test_auth_router.py
│   │           ├── test_token_refresh_flow.py
│   │           └── conftest.py
│   │
│   ├── tenants/                        # Workspace / tenant management
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── workspace_router.py     # CRUD workspaces
│   │   │   ├── membership_router.py    # Invite, remove, change role, list members
│   │   │   └── deps.py                 # get_current_workspace, require_workspace_role
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── workspace_service.py    # create(), update(), delete(), get_for_user()
│   │   │   ├── membership_service.py   # invite(), remove(), change_role(), list_members()
│   │   │   └── dto.py                  # WorkspaceDTO, MemberDTO, InviteDTO
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── workspace.py            # Workspace aggregate root
│   │   │   ├── member.py               # WorkspaceMember entity (user_id + role)
│   │   │   ├── events.py              # WorkspaceCreated, MemberAdded, MemberRemoved, RoleChanged
│   │   │   ├── exceptions.py           # WorkspaceLimitExceeded, MemberAlreadyExists
│   │   │   └── repository.py          # WorkspaceRepository protocol
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: Workspace, WorkspaceMember
│   │   │   ├── workspace_repository.py
│   │   │   └── membership_repository.py
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   └── test_workspace_service.py
│   │       └── integration/
│   │           ├── test_workspace_router.py
│   │           └── conftest.py
│   │
│   ├── onboarding/                     # Signup & channel connection orchestration
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── onboarding_router.py    # POST /onboarding/full — atomic signup + workspace + channel
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── onboarding_service.py   # Orchestrates: create_user → create_workspace → connect_channel
│   │   │   └── dto.py                  # FullOnboardingDTO
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── onboarding.py           # OnboardingSession entity (tracks progress, rollback)
│   │   │   └── events.py              # OnboardingStarted, OnboardingCompleted, OnboardingFailed
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   └── models.py              # SQLAlchemy: OnboardingSession
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   └── test_onboarding_service.py
│   │       └── integration/
│   │           └── test_onboarding_router.py
│   │
│   ├── channels/                       # Messaging channel integrations
│   │   ├── __init__.py
│   │   │
│   │   ├── whatsapp/
│   │   │   ├── __init__.py
│   │   │   ├── api/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── oauth_router.py       # GET /oauth-url, POST /callback
│   │   │   │   ├── channel_router.py     # GET/DELETE /channels
│   │   │   │   └── webhook_router.py     # POST /webhook (Meta ingress), GET /webhook (verify)
│   │   │   ├── application/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── oauth_service.py      # get_authorization_url(), handle_callback()
│   │   │   │   ├── channel_service.py    # list_channels(), disconnect_channel()
│   │   │   │   ├── webhook_service.py    # verify_signature(), parse_payload(), ingest_message()
│   │   │   │   └── dto.py
│   │   │   ├── domain/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── whatsapp_channel.py   # WhatsAppChannel aggregate
│   │   │   │   ├── webhook_payload.py    # Parsed webhook value object
│   │   │   │   ├── events.py            # ChannelConnected, ChannelDisconnected, MessageReceived
│   │   │   │   ├── exceptions.py        # InvalidSignatureError, ChannelAlreadyExists
│   │   │   │   └── repository.py        # WhatsAppChannelRepository protocol
│   │   │   ├── infrastructure/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── models.py            # SQLAlchemy: WhatsAppChannel
│   │   │   │   ├── channel_repository.py
│   │   │   │   ├── meta_client.py       # Meta WhatsApp Cloud API HTTP client (send, mark_read, etc.)
│   │   │   │   ├── meta_oauth.py        # Meta OAuth endpoint wrappers
│   │   │   │   └── webhook_verifier.py  # X-Hub-Signature-256 validation
│   │   │   └── tests/
│   │   │       ├── __init__.py
│   │   │       ├── unit/
│   │   │       │   ├── test_webhook_service.py
│   │   │       │   └── test_oauth_service.py
│   │   │       └── integration/
│   │   │           ├── test_webhook_router.py
│   │   │           └── test_meta_client.py
│   │   │
│   │   └── _template/                  # Template for future channels (telegram, sms, etc.)
│   │       └── ... (same structure as whatsapp/)
│   │
│   ├── agents/                         # AI agent configuration
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── agent_router.py         # CRUD agents, POST /test (dry-run)
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── agent_service.py        # create(), update(), delete(), test_run()
│   │   │   └── dto.py                  # AgentConfigDTO, TestRunDTO
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── agent.py                # Agent aggregate (system_prompt, model, temperature, etc.)
│   │   │   ├── model_selector.py       # ModelSelector value object (maps model → provider + cost)
│   │   │   ├── events.py              # AgentCreated, AgentUpdated, AgentTestRunCompleted
│   │   │   ├── exceptions.py          # AgentLimitExceeded, InvalidModelError
│   │   │   └── repository.py          # AgentRepository protocol
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: Agent
│   │   │   └── agent_repository.py
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   └── test_agent_service.py
│   │       └── integration/
│   │           └── test_agent_router.py
│   │
│   ├── knowledge/                      # Business knowledge base
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── knowledge_router.py     # CRUD entries, POST /reindex
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── knowledge_service.py    # add_entry(), update(), delete(), search(), assemble_context()
│   │   │   └── dto.py
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── entry.py                # KnowledgeEntry entity (type: TEXT/URL, title, content, priority)
│   │   │   ├── events.py              # EntryAdded, EntryUpdated, EntryDeleted, KnowledgeReindexed
│   │   │   └── repository.py          # KnowledgeRepository protocol
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: KnowledgeEntry
│   │   │   ├── knowledge_repository.py
│   │   │   └── url_fetcher.py          # Fetch and parse URL content for URL-type entries
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   └── test_knowledge_service.py
│   │       └── integration/
│   │           └── test_knowledge_router.py
│   │
│   ├── inbox/                          # Conversations & messages (unified inbox)
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── conversation_router.py  # GET list, GET detail, PATCH status, POST handoff/resume
│   │   │   ├── message_router.py       # GET paginated messages, POST manual reply
│   │   │   └── export_router.py        # GET /export (JSON/CSV)
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── conversation_service.py # list(), get_detail(), update_status(), handoff(), resume()
│   │   │   ├── message_service.py      # store_inbound(), send_reply(), get_thread()
│   │   │   ├── message_pipeline.py     # Orchestrates: context → LLM → guardrail → send → store
│   │   │   ├── guardrail_engine.py     # Evaluate guardrails against AI output, return verdict
│   │   │   ├── context_assembler.py    # Build context array for LLM (system + knowledge + history)
│   │   │   ├── export_service.py       # Export conversations as JSON/CSV
│   │   │   └── dto.py
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── conversation.py         # Conversation aggregate root
│   │   │   ├── message.py              # Message entity (direction, content, metadata)
│   │   │   ├── guardrail.py            # Guardrail rule entity + verdict value object
│   │   │   ├── handoff.py              # Handoff value object (assigned_to, reason, resolved_at)
│   │   │   ├── status.py               # ConversationStatus enum (OPEN, PENDING_HANDOFF, RESOLVED, CLOSED)
│   │   │   ├── events.py              # MessageReceived, ReplySent, ConversationFlagged,
│   │   │   │                          #   HandoffInitiated, HandoffResolved, GuardrailBlocked
│   │   │   ├── exceptions.py          # ConversationNotFound, ConversationNotOpen, DuplicateMessage
│   │   │   └── repository.py          # ConversationRepository, MessageRepository protocols
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: Conversation, Message, GuardrailLog
│   │   │   ├── conversation_repository.py
│   │   │   ├── message_repository.py
│   │   │   ├── guardrail_repository.py
│   │   │   └── guardrail_evaluators/
│   │   │       ├── __init__.py
│   │   │       ├── base.py            # GuardrailEvaluator protocol
│   │   │       ├── regex_block.py     # Regex match → BLOCK
│   │   │       ├── pii_detect.py      # PII pattern detection → BLOCK
│   │   │       ├── link_allowlist.py  # URL domain check → STRIP
│   │   │       ├── competitor_block.py # Competitor name matching → BLOCK
│   │   │       └── max_length.py      # Length check → TRUNCATE
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   ├── test_message_pipeline.py
│   │       │   ├── test_guardrail_engine.py
│   │       │   ├── test_context_assembler.py
│   │       │   └── test_conversation_service.py
│   │       └── integration/
│   │           ├── test_conversation_router.py
│   │           ├── test_message_flow.py
│   │           └── conftest.py
│   │
│   ├── customers/                      # Contact / end-customer management
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── customer_router.py      # GET list, GET detail, PATCH, POST block/unblock, merge
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── customer_service.py     # list(), get_detail(), update(), block(), unblock(), merge()
│   │   │   └── dto.py
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── customer.py             # Customer aggregate (whatsapp_name, whatsapp_number, tags)
│   │   │   ├── events.py              # CustomerCreated, CustomerBlocked, CustomerMerged
│   │   │   ├── exceptions.py          # CustomerAlreadyExists, CannotMergeActiveConversation
│   │   │   └── repository.py          # CustomerRepository protocol
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: Customer
│   │   │   └── customer_repository.py
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   └── test_customer_service.py
│   │       └── integration/
│   │           └── test_customer_router.py
│   │
│   ├── billing/                        # Plans, subscriptions, usage metering, Stripe
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── plan_router.py          # GET available plans
│   │   │   ├── subscription_router.py  # POST/PATCH/DELETE subscription
│   │   │   ├── usage_router.py         # GET current usage vs plan limits
│   │   │   └── webhook_router.py       # POST /stripe/webhook (Stripe events)
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── plan_service.py         # list_plans(), get_plan()
│   │   │   ├── subscription_service.py # subscribe(), change_plan(), cancel(), reactivate()
│   │   │   ├── usage_service.py        # get_current_usage(), check_limits(), record_usage()
│   │   │   ├── stripe_service.py       # create_customer(), create_checkout(), handle_webhook()
│   │   │   └── dto.py
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── plan.py                 # Plan aggregate (name, price, limits JSONB)
│   │   │   ├── subscription.py         # Subscription aggregate (workspace → plan, status, stripe_sub_id)
│   │   │   ├── usage_quota.py          # UsageQuota value object (messages, tokens, agents, knowledge)
│   │   │   ├── events.py              # Subscribed, PlanChanged, Cancelled, UsageThresholdReached
│   │   │   ├── exceptions.py          # UsageLimitExceeded, PlanNotFound, AlreadySubscribed
│   │   │   └── repository.py          # PlanRepository, SubscriptionRepository protocols
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: Plan, Subscription, UsageRecord
│   │   │   ├── plan_repository.py
│   │   │   ├── subscription_repository.py
│   │   │   ├── stripe_client.py       # Stripe SDK wrapper (checkout, portal, webhook verification)
│   │   │   └── usage_recorder.py      # Bulk-insert usage events
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   ├── test_subscription_service.py
│   │       │   └── test_usage_service.py
│   │       └── integration/
│   │           └── test_stripe_webhook.py
│   │
│   ├── analytics/                      # Usage analytics, conversation metrics, reporting
│   │   ├── __init__.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── dashboard_router.py     # GET /summary, /timeline, /top-contacts
│   │   │   └── reports_router.py       # POST /generate (async report), GET /download
│   │   ├── application/
│   │   │   ├── __init__.py
│   │   │   ├── dashboard_service.py    # get_summary(), get_timeline(), get_top_contacts()
│   │   │   ├── report_service.py       # generate_report(), get_report_status(), download()
│   │   │   └── dto.py
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── metric.py               # Metric value objects (MessageVolume, TokenUsage, HandoffRate)
│   │   │   ├── dashboard.py            # Dashboard aggregate (workspace-scoped metric collection)
│   │   │   ├── report.py               # Report entity (type, params, status, file_url)
│   │   │   ├── events.py              # ReportGenerated, ReportFailed
│   │   │   └── repository.py          # AnalyticsRepository protocol (read-only aggregations)
│   │   ├── infrastructure/
│   │   │   ├── __init__.py
│   │   │   ├── models.py              # SQLAlchemy: Report (exported report metadata)
│   │   │   ├── analytics_repository.py # Aggregate queries: COUNT, SUM, GROUP BY on usage/messages
│   │   │   └── report_generator.py    # CSV/PDF report generation, S3 upload
│   │   └── tests/
│   │       ├── __init__.py
│   │       ├── unit/
│   │       │   └── test_dashboard_service.py
│   │       └── integration/
│   │           └── test_analytics_router.py
│   │
│   └── audit/                          # Audit trail, compliance logging
│       ├── __init__.py
│       ├── api/
│       │   ├── __init__.py
│       │   └── audit_router.py         # GET /log (queryable, filterable), admin only
│       ├── application/
│       │   ├── __init__.py
│       │   ├── audit_service.py        # record(), query(), export()
│       │   └── dto.py
│       ├── domain/
│       │   ├── __init__.py
│       │   ├── audit_entry.py          # AuditEntry entity (actor, action, resource, diff, timestamp)
│       │   ├── events.py              # AuditableAction (domain event captured by audit listener)
│       │   └── repository.py          # AuditRepository protocol
│       ├── infrastructure/
│       │   ├── __init__.py
│       │   ├── models.py              # SQLAlchemy: AuditEntry
│       │   ├── audit_repository.py
│       │   └── audit_listener.py       # Subscribes to domain events, writes audit entries
│       └── tests/
│           ├── __init__.py
│           ├── unit/
│           │   └── test_audit_service.py
│           └── integration/
│               └── test_audit_router.py
│
├── integrations/                       # External service adapters (cross-module)
│   ├── __init__.py
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── base.py                     # LLMProvider protocol + LLMResponse, LLMConfig
│   │   ├── openai_provider.py          # AsyncOpenAI implementation
│   │   ├── anthropic_provider.py       # Future: Anthropic implementation
│   │   └── factory.py                  # get_llm_provider(model: str) → LLMProvider
│   ├── meta/
│   │   ├── __init__.py
│   │   ├── client.py                   # WhatsApp Cloud API HTTP client
│   │   ├── oauth.py                    # Meta OAuth token exchange
│   │   └── types.py                    # TypedDicts for Meta API request/response shapes
│   ├── email/
│   │   ├── __init__.py
│   │   ├── client.py                   # SMTP/SendGrid/Mailgun email sender
│   │   └── templates.py               # Email template renderer (password reset, invite)
│   └── storage/
│       ├── __init__.py
│       └── s3_client.py               # S3-compatible storage for exports, uploads
│
├── tests/                              # Cross-module & E2E tests
│   ├── __init__.py
│   ├── conftest.py                     # Global fixtures: test DB, Redis, app client, auth headers
│   ├── fixtures/
│   │   ├── __init__.py
│   │   ├── user_fixtures.py
│   │   ├── workspace_fixtures.py
│   │   └── whatsapp_fixtures.py
│   ├── integration/
│   │   ├── test_onboarding_flow.py     # Full onboarding: register → workspace → channel
│   │   └── test_cross_module.py        # Cross-module integration (e.g., billing + tenants)
│   └── e2e/
│       ├── test_whatsapp_reply_flow.py # Webhook → AI reply (recorded HTTP fixtures)
│       └── test_auth_flow.py
│
├── docs/
│   ├── PRD.md
│   ├── SYSTEM_DESIGN.md
│   ├── FOLDER_STRUCTURE.md
│   ├── API_CONTRACTS.md               # Per-module endpoint reference
│   ├── DATABASE.md                    # ERD, table descriptions, migration conventions
│   └── ADR/                           # Architecture Decision Records
│       └── 001-modular-monolith.md
│
└── ops/
    ├── docker/
    │   ├── Dockerfile
    │   ├── Dockerfile.worker
    │   └── docker-compose.yml
    ├── scripts/
    │   ├── migrate.sh                  # Alembic upgrade wrapper
    │   ├── seed.sh                     # Dev seed data
    │   └── worker.sh                   # Dramatiq worker launcher
    └── terraform/                      # Future: IaC
        └── ...
```

## Responsibility of Each Major Folder

### `bootstrap/`

App assembly — wires everything together. Contains the `create_app()` factory, lifespan events, global middleware registration, and the aggregate router that collects every module's router under `/api/v1`. This is the only place that imports from every module. Modules never import from bootstrap.

### `shared/kernel/`

The shared kernel — cross-cutting types and primitives that ALL modules can depend on. Config, base exceptions (`AppException`, `DomainException`, `NotFoundException`), domain value object base classes (`Email`, `Slug`, `EntityId`), the `Result[T, E]` monad for fallible operations. No framework imports (no FastAPI, no SQLAlchemy) — pure Python domain primitives.

### `shared/db/`

Database foundation. `Base` (the shared `DeclarativeBase`), async engine and session factory, `UnitOfWork` context manager, SQLAlchemy mixins (`TimestampMixin`, `UUIDPKMixin`, `SoftDeleteMixin`), and custom column types (`EncryptedString` for at-rest encryption). Every module's `infrastructure/models.py` imports `Base` from here so all models share a single metadata registry — Alembic sees everything with one import.

### `shared/api/`

API infrastructure. Response envelope helpers (`success_response`, `error_response`, `paginated_response`), shared dependencies (`db_session_dep`, pagination params), base router class, error factories (`not_found_error`, `conflict_error`, `forbidden_error`), and middleware (request ID, request logging, rate limiting, CORS wrapper). Modules import the helpers they need; bootstrap imports the middleware.

### `shared/cache/`

Redis caching layer. Client factory with connection pool, `@cached(ttl=300)` decorator with automatic cache key generation, invalidation helpers, and orjson serializer. Modules use this for: user session caching, workspace config caching, LLM response caching, rate limit counters, deduplication.

### `shared/tasks/`

Background task infrastructure. Dramatiq broker config, actor base class with standardized retry/timeout/error handling, task middleware (logging context, workspace context propagation, Sentry integration), and cron-style scheduling for recurring jobs (cleanup, billing sync, usage aggregation).

### `shared/clients/`

HTTP client toolkit. `httpx.AsyncClient` factory with connection pooling, automatic retry (exponential backoff), timeout configuration, circuit breaker (open → half-open → closed state machine), and a token-bucket rate limiter for outbound API calls. Used by every integration that calls an external API.

### `shared/utils/`

Utility functions. Password hashing/verification (passlib bcrypt), JWT encode/decode (python-jose), structlog configuration, orjson serialization wrappers, AES-256-GCM encrypt/decrypt for secrets at rest, and UUIDv7 generator (time-ordered, DB-index-friendly).

### `shared/events/`

In-process event bus. Lightweight publish/subscribe — modules publish domain events, other modules subscribe. Used for cross-module decoupling: `billing` subscribes to `inbox.MessageSent` to increment usage counters; `audit` subscribes to everything to write audit trails. No external message broker needed in-process.

### `modules/<name>/domain/`

The core of each module — zero framework dependencies. Contains the aggregate root, entities, value objects, domain events, domain exceptions, and repository *protocols* (abstract interfaces — not implementations). This layer encodes business rules and is the most protected part of the codebase. Nothing in `domain/` imports FastAPI, SQLAlchemy, or any infrastructure concern.

### `modules/<name>/application/`

Use-case layer. Service classes that orchestrate domain objects to fulfill a specific use case. Services depend on repository protocols (injected via FastAPI's `Depends()`), call domain methods, publish events, and return DTOs. This is where transactions are managed and cross-module coordination happens. Application services never touch HTTP or SQL directly.

### `modules/<name>/infrastructure/`

Persistence and external adapters. SQLAlchemy ORM models (mapped to domain aggregates), concrete repository implementations, and external API clients. This layer implements the protocols defined in `domain/` and is the only place that imports SQLAlchemy, httpx, or third-party SDKs.

### `modules/<name>/api/`

FastAPI route definitions + module-specific dependencies. Routers call application services (injected via `Depends()`), handle HTTP concerns (status codes, headers, request parsing), and return response envelopes. Thin — no business logic. The module's `deps.py` provides module-specific FastAPI dependencies (`get_current_workspace`, `require_workspace_role`).

### `modules/<name>/tests/`

Each module carries its own tests, split into `unit/` (test domain logic and application services with mocked infrastructure) and `integration/` (test API routes with real test DB and Redis). Each module has its own `conftest.py` for module-local fixtures.

### `integrations/`

Cross-module external service adapters. Unlike module-level infrastructure (which serves one domain), integrations are shared — `integrations/llm/` is used by both `inbox` (message pipeline) and `agents` (test run). Each integration exposes a protocol (for test mocking) and at least one concrete implementation. Modules depend on the protocol, not the implementation.

### `tests/` (root level)

Cross-module integration tests and end-to-end tests. These tests span multiple modules — onboarding flow touches `iam` → `tenants` → `channels/whatsapp`. E2E tests use recorded HTTP fixtures (VCR pattern) for external APIs. The root `conftest.py` provides global fixtures: test database, Redis, authenticated HTTP client, seed helpers.

### `docs/`

All engineering documentation lives with the code. PRD, system design, this folder structure doc, API contracts (per-module endpoint reference), database ERD and conventions, and Architecture Decision Records.

### `ops/`

Operations artifacts. Dockerfiles (separate for API and worker), docker-compose for local dev, shell scripts (migrations, seeding, worker launcher), and future Terraform for infrastructure-as-code.

## Module Dependency Rules

```
┌──────────────────────────────────────────────┐
│                  bootstrap                    │
│         (imports from ALL modules)            │
└──────────────────────────────────────────────┘
                      │
         ┌────────────┼────────────┐
         ▼            ▼            ▼
    ┌─────────┐  ┌─────────┐  ┌─────────┐
    │ module  │  │ module  │  │ module  │
    │   A     │  │   B     │  │   C     │
    └────┬────┘  └────┬────┘  └────┬────┘
         │            │            │
         └────────────┼────────────┘
                      │
                      ▼
         ┌────────────────────────┐
         │     shared/*           │
         │  kernel, db, api,      │
         │  cache, tasks, utils   │
         └────────────────────────┘
                      │
                      ▼
         ┌────────────────────────┐
         │    integrations/       │
         │  llm, meta, email,     │
         │  storage               │
         └────────────────────────┘
```

**Rules**:

1. **`bootstrap`** is the composition root — it imports every module to wire routes and lifespan. Nothing imports bootstrap.
2. **`modules/<name>/domain`** must NOT import from any other module or framework. Only `shared/kernel` types are allowed.
3. **`modules/<name>/application`** may import from its own `domain`, `shared/*`, and other modules' `application` services (cross-module coordination). It may NOT import from any `infrastructure` or `api`.
4. **`modules/<name>/infrastructure`** implements `domain` protocols. May import from `shared/db`, `shared/cache`, `shared/clients`, and `integrations/`.
5. **`modules/<name>/api`** may import from its own `application` (services, DTOs) and `shared/api`. Never imports `infrastructure` directly (services abstract that).
6. **`shared/`** never imports from `modules/` or `integrations/`. It is the foundation.
7. **`integrations/`** imports from `shared/clients` and `shared/kernel`. Never from `modules/`.
8. **Cross-module communication**: Module A's `application` service can call Module B's `application` service (injected). For fire-and-forget, use `shared/events` — Module A publishes `MessageReceived`, Module B (billing) subscribes and increments usage counters.

## Why This Structure

| Concern | Solution |
|---------|----------|
| **Discoverability** | A developer tasked with "add a guardrail type" knows to look in `modules/inbox/infrastructure/guardrail_evaluators/`. Everything about guardrails is in one module. |
| **Testability** | Each module's `domain` and `application` can be unit-tested with mocked infrastructure. API layer tested with real DB via test fixtures. |
| **Migration safety** | Module boundaries are explicit. If WhatsApp needs to become its own service later: extract `modules/channels/whatsapp/` + `integrations/meta/` → new repo. The protocol interfaces are already there. |
| **Team scaling** | Multiple teams can work in different modules with minimal merge conflicts. Shared kernel changes require broader review. |
| **Framework independence** | Domain logic has zero FastAPI/SQLAlchemy imports. If we swap frameworks, domain code survives untouched. |
| **CI parallelization** | Test suites are module-scoped — CI can run `modules/iam/tests`, `modules/inbox/tests`, etc. in parallel. |
