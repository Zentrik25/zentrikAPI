from app.modules.admin.infrastructure.repository import AdminRepository, UsageEntry


class GetUsageOverviewQuery:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def execute(self) -> tuple[list[UsageEntry], list[UsageEntry]]:
        return await self._repo.get_usage_overview()
