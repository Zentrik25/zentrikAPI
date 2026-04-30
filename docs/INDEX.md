# Documentation Index

These docs hold detailed explanations. They are NOT auto-loaded by Claude. Read only when explicitly asked or when implementing a feature that requires deep context.

| Doc | Contents | When to Read |
|-----|----------|--------------|
| [prd.md](prd.md) | Product requirements, user stories, MVP scope | New feature planning |
| [system-design.md](system-design.md) | Full architecture, tech decisions, trade-offs | Architectural changes |
| [folder-structure.md](folder-structure.md) | Complete file tree with justifications | Adding modules, restructuring |
| [roadmap.md](roadmap.md) | Build phases A–Z with detailed steps | Sprint planning |
| [api-contracts.md](api-contracts.md) | All endpoints, schemas, auth requirements | Adding endpoints |
| [database.md](database.md) | Full schema, indexes, migration strategy | DB changes |
| [meta-whatsapp.md](meta-whatsapp.md) | WhatsApp Cloud API integration details | WhatsApp work |
| [ai-pipeline.md](ai-pipeline.md) | AI reply pipeline architecture, LLM strategy | Agent/reply work |
| [guardrails.md](guardrails.md) | Content safety rules, PII detection | Guardrail work |
| [billing.md](billing.md) | Stripe integration, plans, metering | Billing work |
| [testing.md](testing.md) | Test strategy, pyramid, CI setup | Test infrastructure |
| [production-readiness.md](production-readiness.md) | Launch checklist, ops requirements | Pre-launch |

**Claude Note:** Start with the module CLAUDE.md. Only load docs if the task requires deep context that the CLAUDE.md doesn't cover.
