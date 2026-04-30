from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.modules.admin.infrastructure.repository import AdminRepository, UserProjection


@dataclass
class ListUsersResult:
    users: list[UserProjection]
    total: int
    page: int
    page_size: int


class ListUsersQuery:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def execute(
        self,
        *,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        is_banned: bool | None = None,
        is_platform_admin: bool | None = None,
    ) -> ListUsersResult:
        users, total = await self._repo.list_users(
            page=page,
            page_size=page_size,
            search=search,
            is_banned=is_banned,
            is_platform_admin=is_platform_admin,
        )
        return ListUsersResult(
            users=users,
            total=total,
            page=page,
            page_size=page_size,
        )
