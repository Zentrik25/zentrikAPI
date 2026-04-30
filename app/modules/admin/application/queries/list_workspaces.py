from __future__ import annotations

from dataclasses import dataclass

from app.modules.admin.infrastructure.repository import AdminRepository, WorkspaceProjection


@dataclass
class ListWorkspacesResult:
    workspaces: list[WorkspaceProjection]
    total: int
    page: int
    page_size: int


class ListWorkspacesQuery:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def execute(
        self,
        *,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        status: str | None = None,
    ) -> ListWorkspacesResult:
        workspaces, total = await self._repo.list_workspaces(
            page=page,
            page_size=page_size,
            search=search,
            status=status,
        )
        return ListWorkspacesResult(
            workspaces=workspaces,
            total=total,
            page=page,
            page_size=page_size,
        )
