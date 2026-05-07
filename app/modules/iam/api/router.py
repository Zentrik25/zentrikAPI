from __future__ import annotations

import uuid

import redis.asyncio as aioredis

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.api.schemas import (
    DeleteAccountRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.modules.iam.application.services.auth_app_service import AuthAppService
from app.shared.api.deps import (
    get_access_token,
    get_current_user_id,
    get_db_session,
    get_redis_blacklist,
)
from app.shared.api.errors import forbidden
from app.shared.api.rate_limit import rate_limit
from app.shared.api.responses import success_response
from app.shared.cache.token_blacklist import add_to_blacklist, is_blacklisted

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(3, 60))])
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


@router.post("/login", dependencies=[Depends(rate_limit(5, 60))])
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


@router.post("/refresh", dependencies=[Depends(rate_limit(10, 60))])
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    tokens = await svc.rotate_refresh_token(body.refresh_token)
    return success_response(message="Token refreshed", data=tokens)


@router.post("/forgot-password", dependencies=[Depends(rate_limit(3, 60))])
async def forgot_password(
    body: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    await svc.forgot_password(email=body.email)
    return success_response(
        message="If the email is registered, a password reset link has been sent",
    )


@router.post("/reset-password", dependencies=[Depends(rate_limit(5, 60))])
async def reset_password(
    body: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    await svc.reset_password(token=body.token, new_password=body.new_password)
    return success_response(message="Password has been reset successfully")


@router.post("/verify-email", dependencies=[Depends(rate_limit(5, 60))])
async def verify_email(
    body: VerifyEmailRequest,
    redis: aioredis.Redis = Depends(get_redis_blacklist),
    db: AsyncSession = Depends(get_db_session),
):
    if await is_blacklisted(redis, body.token):
        return success_response(message="Email verified successfully")
    svc = AuthAppService(db)
    await svc.verify_email(token=body.token)
    await add_to_blacklist(redis, body.token)
    return success_response(message="Email verified successfully")


@router.post("/logout")
async def logout(
    body: LogoutRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    access_token: str = Depends(get_access_token),
    redis: aioredis.Redis = Depends(get_redis_blacklist),
    db: AsyncSession = Depends(get_db_session),
):
    await add_to_blacklist(redis, access_token)
    svc = AuthAppService(db)
    await svc.logout(body.refresh_token, caller_user_id=user_id)
    return success_response(message="Logged out successfully")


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


@router.patch("/me")
async def update_profile(
    body: UpdateProfileRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    user = await svc.update_profile(
        user_id=user_id,
        full_name=body.full_name,
        email=body.email,
        current_password=body.current_password,
        new_password=body.new_password,
    )
    return success_response(
        message="Profile updated",
        data={"user": UserResponse.model_validate(user)},
    )


@router.delete("/account", status_code=status.HTTP_200_OK)
async def delete_account(
    body: DeleteAccountRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    access_token: str = Depends(get_access_token),
    redis: aioredis.Redis = Depends(get_redis_blacklist),
    db: AsyncSession = Depends(get_db_session),
):
    svc = AuthAppService(db)
    await svc.delete_account(user_id=user_id, current_password=body.current_password)
    await add_to_blacklist(redis, access_token)
    return success_response(message="Account deleted successfully")
