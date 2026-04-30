from app.modules.admin.infrastructure.repository import AdminRepository, SystemMetrics


class GetSystemMetricsQuery:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def execute(self) -> SystemMetrics:
        return await self._repo.get_system_metrics()
