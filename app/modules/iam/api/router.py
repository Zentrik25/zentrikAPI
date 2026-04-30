from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.api.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    UserResponse,
)
from app.modules.iam.application.services.auth_app_service import AuthAppService
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.errors import forbidden
from app.shared.api.responses import success_response

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_db_session),
):
    from app.modules.admin.infrastructure.kill_switch import is_registration_enabled

    if not await is_registration_enabled(db):
        raise forbidden("Registration is currently disabled")

    svc = AuthAppService(db)
    user = await svc.register(
        email=body.email,
        password=body.password,
        full_name=body.full_name,
    )
    return success_response(
        message="Registration successful",
        data={"user": UserResponse.model_validate(user)},
    )


@router.post("/login")
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    result = await svc.login(email=body.email, password=body.password)
    return success_response(
        message="Login successful",
        data={
            "user": UserResponse.model_validate(result["user"]),
            "access_token": result["access_token"],
            "refresh_token": result["refresh_token"],
        },
    )


@router.post("/refresh")
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    tokens = await svc.rotate_refresh_token(body.refresh_token)
    return success_response(message="Token refreshed", data=tokens)


@router.get("/me")
async def me(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    user = await svc.get_current_user(user_id)
    return success_response(
        message="User retrieved",
        data={"user": UserResponse.model_validate(user)},
    )
