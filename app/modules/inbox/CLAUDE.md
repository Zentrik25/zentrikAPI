# Inbox Module

Human handoff and conversation management: flag conversations for human review, assign to team members, conversation status tracking, internal notes.

## Boundaries

- Owns: `conversation_assignments` table, `handoff_queue` table, `internal_notes` table
- Does NOT own: message storage (→ channels/whatsapp), customer profiles (→ customers), auto-replies (→ agents)
- Depends on: tenants module, channels/whatsapp for message refs, customers for contact refs

## Files to Inspect First

1. `app/modules/inbox/api/router.py`
2. `app/modules/inbox/api/schemas.py`
3. `app/modules/inbox/domain/models.py` — Assignment, HandoffRequest ORM
4. `app/modules/inbox/application/assignment_service.py` — routing logic
5. `app/modules/inbox/application/handoff_service.py` — escalation logic

## Local Rules

- Handoff triggers: manual flag, confidence below threshold, guardrail violation, working hours ended, agent escalation keyword.
- Assignment states: UNASSIGNED, ASSIGNED, IN_PROGRESS, RESOLVED, CLOSED.
- Only ADMIN and MODERATOR roles can assign conversations.
- Internal notes are not visible to the customer.

## Test Commands

```bash
pytest app/modules/inbox/tests/ -v
pytest --cov=app/modules/inbox --cov-report=term
```

## Do Not Touch

- Message webhook processing — channels module
- AI reply generation — agents module
- Role/permission definitions — tenants module (or IAM)
