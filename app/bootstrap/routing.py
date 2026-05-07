from __future__ import annotations

from fastapi import APIRouter, FastAPI

from app.modules.admin.api.router import router as admin_router
from app.modules.agents.api.router import router as agents_router
from app.modules.channels.whatsapp.api.router import router as whatsapp_router
from app.modules.health.api.router import router as health_router
from app.modules.iam.api.router import router as auth_router
from app.modules.inbox.api.router import router as inbox_router
from app.modules.knowledge.api.router import router as knowledge_router
from app.modules.onboarding.api.router import router as onboarding_router
from app.modules.tenants.api.router import router as workspaces_router
from app.shared.kernel.config import settings

root_router = APIRouter()
root_router.include_router(health_router, tags=["Health"])

api_v1_router = APIRouter(prefix=settings.api_v1_prefix)


def register_routes(app: FastAPI) -> None:
    app.include_router(root_router)

    api_v1_router.include_router(auth_router)
    api_v1_router.include_router(workspaces_router)
    api_v1_router.include_router(onboarding_router)
    api_v1_router.include_router(whatsapp_router)
    api_v1_router.include_router(inbox_router)
    api_v1_router.include_router(agents_router)
    api_v1_router.include_router(knowledge_router)
    api_v1_router.include_router(admin_router)
    app.include_router(api_v1_router)
