# Zentrik API

Backend API for the Zentrik AI-powered WhatsApp automation platform.

**Stack**: FastAPI + SQLAlchemy 2.0 (async) + PostgreSQL + Redis + Alembic + Dramatiq

**Architecture**: Modular monolith with DDD-lite module boundaries.

## Quick Start

### Prerequisites

- Python 3.12+
- PostgreSQL 16+ (or SQLite for development)
- Redis 7+

### Setup

```bash
# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# 2. Install dependencies
pip install -e ".[dev]"

# 3. Configure environment
cp .env.example .env
# Edit .env — at minimum set JWT_SECRET_KEY

# 4. Run migrations
alembic upgrade head

# 5. Start the server
uvicorn app.main:app --reload
```

### Verify

```bash
curl http://localhost:8000/health
# {"success":true,"message":"Service is healthy","data":{"status":"ok"}}
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) for interactive API docs (development mode only).

## Project Structure

```
app/
├── main.py                    # Entry point
├── bootstrap/                 # App assembly: factory, middleware, routing, lifespan
├── shared/                    # Cross-cutting: kernel types, DB session, API helpers, cache
├── modules/                   # Domain modules (each self-contained with api/application/domain/infrastructure)
│   └── health/                # Health check module
└── integrations/              # External service adapters (LLM, Meta, Stripe, email)

alembic/                       # Database migrations
docs/                          # Engineering documentation
tests/                         # Cross-module integration + E2E tests
```

## API Conventions

- **Envelope**: every response uses `{"success": bool, "message": str, "data": T | null}`
- **Errors**: `{"success": false, "message": "...", "error_code": "..."}` with appropriate HTTP status
- **Versioning**: `/api/v1/` prefix on all versioned endpoints

## Environment Variables

See `.env.example` for the full list. Required variables:

| Variable | Purpose |
|----------|---------|
| `JWT_SECRET_KEY` | Signing key for JWT tokens |
| `DATABASE_URL` | Database connection string |
| `REDIS_URL` | Redis connection string |

## Documentation

- [PRD](docs/PRD.md) — Product requirements and scope
- [System Design](docs/SYSTEM_DESIGN.md) — Architecture and technical decisions
- [Folder Structure](docs/FOLDER_STRUCTURE.md) — Module layout and conventions
- [Roadmap](docs/ROADMAP.md) — A-Z phased build plan

## License

Proprietary. All rights reserved.
