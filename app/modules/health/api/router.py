from __future__ import annotations

from typing import Any

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health_check() -> dict[str, Any]:
    """Liveness probe.

    Returns 200 when the process is alive and able to handle requests.
    This endpoint intentionally does NOT check database or Redis — it is
    a process-level liveness check suitable for the load balancer.
    """
    return {
        "success": True,
        "message": "Service is healthy",
        "data": {"status": "ok"},
    }
