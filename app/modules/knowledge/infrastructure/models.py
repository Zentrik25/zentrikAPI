from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.knowledge.domain.entities import KnowledgeStatus, KnowledgeType
from app.shared.db.base import Base, TenantMixin, TimestampMixin


class KnowledgeEntryModel(Base, TimestampMixin, TenantMixin):
    __tablename__ = "knowledge_entries"

    __table_args__ = (
        Index("ix_knowledge_entries_tenant_type_status", "tenant_id", "knowledge_type", "status"),
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    knowledge_type: Mapped[str] = mapped_column(
        String(32), default=KnowledgeType.GENERAL.value, nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default=KnowledgeStatus.ACTIVE.value, nullable=False, index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
