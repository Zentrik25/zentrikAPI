from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

import redis.asyncio as aioredis

from app.shared.cache.redis import get_redis_client_or_fail
from app.shared.cache.token_blacklist import is_blacklisted
from app.shared.db.session import get_db
from app.shared.kernel.exceptions import ForbiddenException, UnauthorizedException
from app.shared.kernel.security import decode_token

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that provides an async DB session per request."""
    async for session in get_db():
        yield session


async def get_redis_blacklist() -> aioredis.Redis:
    """Return a Redis client for token blacklisting.

    Fails-closed with 503 if Redis is unavailable so that blacklist
    checks never silently pass.
    """
    return await get_redis_client_or_fail()


async def get_access_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    """Extract and validate the Bearer token from the Authorization header."""
    if credentials is None:
        raise UnauthorizedException("Missing authorization header")
    return credentials.credentials


async def get_current_user_id(
    token: str = Depends(get_access_token),
    redis: aioredis.Redis = Depends(get_redis_blacklist),
) -> uuid.UUID:
    """Decode the JWT, check the blacklist, and return the authenticated user's UUID."""
    claims = decode_token(token, expected_type="access")
    if await is_blacklisted(redis, token):
        raise UnauthorizedException("Token has been revoked")
    return uuid.UUID(claims["sub"])


# ── Admin auth dependencies ───────────────────────────────────────


async def get_current_user_entity(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    """Return the full User entity (dataclass) for the authenticated user."""
    from sqlalchemy import select

    from app.modules.iam.infrastructure.models import UserModel
    from app.modules.iam.infrastructure.repository import _to_user

    result = await db.execute(select(UserModel).where(UserModel.id == user_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise UnauthorizedException("User not found")
    return _to_user(model)


async def require_platform_admin(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> bool:
    """Raise ForbiddenException unless the caller is a platform admin.

    Returns True so that callers must consume the return value, preventing
    silent removal of the dependency from a route signature.
    """
    from sqlalchemy import select

    from app.modules.iam.infrastructure.models import UserModel

    result = await db.execute(
        select(UserModel.is_platform_admin, UserModel.is_super_admin).where(
            UserModel.id == user_id
        )
    )
    row = result.one_or_none()
    if row is None:
        raise UnauthorizedException("User not found")
    is_pa, is_sa = row
    if not is_pa and not is_sa:
        raise ForbiddenException("Platform admin privileges required")
    return True


async def require_super_admin(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
) -> bool:
    """Raise ForbiddenException unless the caller is a super admin.
    Returns True so downstream handlers can use the flag directly.
    """
    from sqlalchemy import select

    from app.modules.iam.infrastructure.models import UserModel

    result = await db.execute(
        select(UserModel.is_super_admin).where(UserModel.id == user_id)
    )
    row = result.one_or_none()
    if row is None:
        raise UnauthorizedException("User not found")
    is_sa = row[0]
    if not is_sa:
        raise ForbiddenException("Super admin privileges required")
    return True
