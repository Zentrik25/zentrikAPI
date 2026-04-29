# Zentrik API

Backend API for Zentrik.

## Phase A
- FastAPI app bootstrap
- environment config
- logging
- database session
- health endpoint

## Run locally

1. Create virtual environment
2. Install dependencies
3. Copy `.env.example` to `.env`
4. Start app

```bash
uvicorn app.main:app --reload