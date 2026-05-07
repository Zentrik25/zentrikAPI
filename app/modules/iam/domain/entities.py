from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class User:
    id: uuid.UUID
    email: str
    password_hash: str
    full_name: str
    email_verified: bool = False
    is_active: bool = True
    is_platform_admin: bool = False
    is_super_admin: bool = False
    is_banned: bool = False
    banned_at: datetime | None = None
    banned_reason: str | None = None
    failed_login_attempts: int = 0
    locked_until: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def is_locked(self) -> bool:
        if self.locked_until is None:
            return False
        now = datetime.now(UTC)
        lock = self.locked_until
        if lock.tzinfo is None:
            lock = lock.replace(tzinfo=UTC)
        return now < lock

    def deactivate(self) -> None:
        self.is_active = False

    def activate(self) -> None:
        self.is_active = True

    def verify_email(self) -> None:
        self.email_verified = True

    def ban(self, reason: str | None = None) -> None:
        self.is_banned = True
        self.banned_at = datetime.now(UTC)
        self.banned_reason = reason

    def unban(self) -> None:
        self.is_banned = False
        self.banned_at = None
        self.banned_reason = None

    def promote_to_platform_admin(self) -> None:
        self.is_platform_admin = True

    def demote_from_platform_admin(self) -> None:
        self.is_platform_admin = False
        self.is_super_admin = False

    def promote_to_super_admin(self) -> None:
        self.is_platform_admin = True
        self.is_super_admin = True

    def demote_from_super_admin(self) -> None:
        self.is_super_admin = False

    def update_profile(
        self,
        full_name: str | None = None,
        email: str | None = None,
        password_hash: str | None = None,
    ) -> None:
        if full_name is not None:
            self.full_name = full_name
        if email is not None:
            self.email = email
        if password_hash is not None:
            self.password_hash = password_hash

    def mark_deleted(self) -> None:
        self.deactivate()
        self.email = f"deleted_{self.id}@deleted.local"


@dataclass
class RefreshToken:
    id: uuid.UUID
    user_id: uuid.UUID
    token_hash: str
    family_id: uuid.UUID
    expires_at: datetime
    created_at: datetime | None = None
    revoked_at: datetime | None = None

    def is_expired(self) -> bool:
        now = datetime.now(UTC)
        expires = self.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        return now > expires

    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    def revoke(self) -> None:
        self.revoked_at = datetime.now(UTC)


@dataclass
class PasswordReset:
    id: uuid.UUID
    user_id: uuid.UUID
    token_hash: str
    expires_at: datetime
    used_at: datetime | None = None
    created_at: datetime | None = None

    def is_expired(self) -> bool:
        now = datetime.now(UTC)
        expires = self.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        return now > expires

    def mark_used(self) -> None:
        self.used_at = datetime.now(UTC)
