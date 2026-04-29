from fastapi import APIRouter, FastAPI

from app.shared.api.responses import success_response

health_router = APIRouter(tags=["Health"])


@health_router.get("/health")
async def health_check():
    return success_response(
        message="Service is healthy",
        data={"status": "ok"},
    )


def register_routes(app: FastAPI) -> None:
    app.include_router(health_router)