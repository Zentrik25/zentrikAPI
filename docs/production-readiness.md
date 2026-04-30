# Production Readiness Checklist

> Launch readiness criteria. Not auto-loaded. Read on demand.

## Security

- [ ] All secrets in env vars / secret manager, never in code
- [ ] JWT access/refresh token flow implemented
- [ ] Password hashing (bcrypt, factor 12)
- [ ] RLS enforced on all tenant-scoped queries
- [ ] WhatsApp webhook signature verification
- [ ] Stripe webhook signature verification
- [ ] Rate limiting on auth endpoints
- [ ] Rate limiting on general API
- [ ] HTTPS enforced
- [ ] CORS configured (production domains only)
- [ ] CSP headers set
- [ ] Security audit completed (OWASP Top 10)

## Reliability

- [ ] Database connection pooling (min 5, max 20)
- [ ] Redis connection pooling
- [ ] Graceful shutdown (drain connections)
- [ ] Health check endpoint (`/health`)
- [ ] Readiness check (DB + Redis connected)
- [ ] Background task retry logic (Celery/Dramatiq)
- [ ] Dead letter queue for failed tasks
- [ ] Circuit breaker on external API calls (Meta, OpenAI, Stripe)
- [ ] Graceful degradation (AI offline → fallback message)

## Observability

- [ ] Structured logging (JSON to stdout/stderr)
- [ ] Request ID on every request
- [ ] Request logging middleware (method, path, duration, status)
- [ ] Error tracking (Sentry or similar)
- [ ] Performance monitoring (APM)
- [ ] WhatsApp message delivery tracking
- [ ] AI reply latency tracking
- [ ] Stripe webhook success/failure tracking
- [ ] Alerting: API error rate > 1%, P95 latency > 2s, webhook failures

## Infrastructure

- [ ] Docker container for app
- [ ] docker-compose for local dev (app, postgres, redis)
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] Database backup strategy (daily, point-in-time)
- [ ] Migration run before deploy
- [ ] Blue-green or rolling deploy
- [ ] Environment parity (dev, staging, prod)

## Data

- [ ] GDPR compliance (data export, deletion)
- [ ] PII handling (phone numbers treated as sensitive)
- [ ] Data retention policy
- [ ] Backup restore tested
- [ ] Database encryption at rest

## WhatsApp-Specific

- [ ] Webhook endpoint publicly accessible (HTTPS)
- [ ] Webhook registered in Meta App dashboard
- [ ] Phone number verified by Meta
- [ ] Message templates submitted and approved
- [ ] Message status webhook handled (sent/delivered/read/failed)
- [ ] Rate limit handling tested
- [ ] Media download/upload tested
- [ ] Embedded signup flow tested end-to-end

## Billing-Specific

- [ ] Stripe webhook endpoint publicly accessible
- [ ] Webhook signing secret configured
- [ ] All required webhook events handled
- [ ] Plan limits enforced
- [ ] Usage metering accurate
- [ ] Checkout flow tested
- [ ] Customer portal tested
- [ ] Invoice webhook handled
- [ ] Payment failure handled (dunning)

## AI-Specific

- [ ] LLM provider failover tested
- [ ] Guardrails passing with acceptable false-positive rate
- [ ] Knowledge retrieval returning relevant results
- [ ] Response time < 10s P95
- [ ] Token usage tracked per tenant
- [ ] Prompt injection resistance tested
- [ ] Hallucination rate acceptable

## Launch

- [ ] Load testing complete (target: 100 req/s sustained)
- [ ] Documentation complete (API docs, setup guide)
- [ ] On-call rotation established
- [ ] Runbook for common incidents
- [ ] Rollback plan tested
- [ ] Launch checklist signed off
