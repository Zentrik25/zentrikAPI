from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.session import get_db
from app.shared.kernel.exceptions import UnauthorizedException
from app.shared.kernel.security import decode_token

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that provides an async DB session per request."""
    async for session in get_db():
        yield session


async def get_access_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    """Extract and validate the Bearer token from the Authorization header."""
    if credentials is None:
        raise UnauthorizedException("Missing authorization header")
    return credentials.credentials


async def get_current_user_id(
    token: str = Depends(get_access_token),
) -> uuid.UUID:
    """Decode the JWT and return the authenticated user's UUID."""
    claims = decode_token(token)
    if claims.get("type") != "access":
        raise UnauthorizedException("Invalid token type")
    return uuid.UUID(claims["sub"])
