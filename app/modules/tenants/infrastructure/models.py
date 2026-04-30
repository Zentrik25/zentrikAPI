from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.tenants.domain.entities import WorkspaceStatus
from app.shared.db.base import Base, TimestampMixin


class WorkspaceModel(Base, TimestampMixin):
    """ORM model for a workspace (tenant).

    Table is named `tenants` so it matches `app.shared.db.base.TenantMixin.tenant_id`,
    which other modules use to scope their rows to a workspace.
    """

    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(50), unique=True, index=True, nullable=False
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default=WorkspaceStatus.ACTIVE.value,
        nullable=False,
        index=True,
    )
