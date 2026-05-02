"""Tests for progressive account lockout in LoginUserHandler."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.modules.iam.application.commands.login_user import (
    LoginUserCommand,
    LoginUserHandler,
    _lockout_duration,
)
from app.modules.iam.domain.entities import User
from app.modules.iam.domain.repository import UserRepository
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.shared.kernel.exceptions import UnauthorizedException


def _make_user(
    *,
    attempts: int = 0,
    locked_until: datetime | None = None,
    is_active: bool = True,
    is_banned: bool = False,
) -> User:
    return User(
        id=uuid.uuid4(),
        email="test@example.com",
        password_hash=PasswordHasher().hash("correct-password"),
        full_name="Test User",
        email_verified=True,
        is_active=is_active,
        is_banned=is_banned,
        failed_login_attempts=attempts,
        locked_until=locked_until,
    )


class TestLockoutDuration:
    def test_no_lockout_below_5(self) -> None:
        assert _lockout_duration(4) == timedelta(0)

    def test_5_minutes_at_5(self) -> None:
        assert _lockout_duration(5) == timedelta(minutes=5)

    def test_30_minutes_at_10(self) -> None:
        assert _lockout_duration(10) == timedelta(minutes=30)

    def test_24_hours_at_20(self) -> None:
        assert _lockout_duration(20) == timedelta(hours=24)


class StubUserRepository:
    """In-memory stub that implements the UserRepository protocol."""

    def __init__(self) -> None:
        self._users: dict[uuid.UUID, User] = {}
        self.last_updated: User | None = None

    def add_user(self, user: User) -> None:
        self._users[user.id] = user

    async def find_by_email(self, email: str) -> User | None:
        for user in self._users.values():
            if user.email == email:
                return user
        return None

    async def update(self, user: User) -> User:
        self._users[user.id] = user
        self.last_updated = user
        return user

    # Unused stubs required by the protocol.
    async def find_by_id(self, user_id: uuid.UUID) -> User | None:  # noqa: ARG002
        return None

    async def save(self, user: User) -> User:
        return user

    async def delete(self, user_id: uuid.UUID) -> None:  # noqa: ARG002
        pass


def _make_handler(repo: StubUserRepository) -> LoginUserHandler:
    token_svc = AsyncMock()
    token_svc.issue_tokens = AsyncMock(
        return_value={
            "access_token": "fake-access",
            "refresh_token": "fake-refresh",
        }
    )
    return LoginUserHandler(
        user_repo=repo,
        password_hasher=PasswordHasher(),
        token_service=token_svc,
    )


class TestProgressiveLockout:
    async def test_failed_attempt_below_threshold_does_not_lock(self) -> None:
        """4 failed attempts should not lock the account."""
        repo = StubUserRepository()
        user = _make_user(attempts=3)
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="wrong")
        with pytest.raises(UnauthorizedException, match="Invalid email"):
            await handler.handle(cmd)

        assert repo.last_updated is not None
        assert repo.last_updated.failed_login_attempts == 4
        assert repo.last_updated.locked_until is None

    async def test_5th_failed_attempt_locks_for_5_minutes(self) -> None:
        """The 5th failed attempt locks the account for 5 minutes."""
        repo = StubUserRepository()
        user = _make_user(attempts=4)
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="wrong")
        with pytest.raises(UnauthorizedException, match="Invalid email"):
            await handler.handle(cmd)

        updated = repo.last_updated
        assert updated is not None
        assert updated.failed_login_attempts == 5
        assert updated.locked_until is not None
        lockout_minutes = (updated.locked_until - datetime.now(UTC)).total_seconds() / 60
        assert 4 <= lockout_minutes <= 5

    async def test_10th_failed_attempt_locks_for_30_minutes(self) -> None:
        """The 10th failed attempt locks the account for 30 minutes."""
        repo = StubUserRepository()
        user = _make_user(attempts=9)
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="wrong")
        with pytest.raises(UnauthorizedException, match="Invalid email"):
            await handler.handle(cmd)

        updated = repo.last_updated
        assert updated is not None
        assert updated.failed_login_attempts == 10
        assert updated.locked_until is not None
        lockout_minutes = (updated.locked_until - datetime.now(UTC)).total_seconds() / 60
        assert 29 <= lockout_minutes <= 30

    async def test_20th_failed_attempt_locks_for_24_hours(self) -> None:
        """The 20th failed attempt locks the account for 24 hours."""
        repo = StubUserRepository()
        user = _make_user(attempts=19)
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="wrong")
        with pytest.raises(UnauthorizedException, match="Invalid email"):
            await handler.handle(cmd)

        updated = repo.last_updated
        assert updated is not None
        assert updated.failed_login_attempts == 20
        assert updated.locked_until is not None
        lockout_hours = (updated.locked_until - datetime.now(UTC)).total_seconds() / 3600
        assert 23 <= lockout_hours <= 24


class TestLockoutBlocksCorrectPassword:
    async def test_correct_password_blocked_while_locked(self) -> None:
        """A locked account cannot log in even with the correct password."""
        repo = StubUserRepository()
        user = _make_user(
            attempts=5,
            locked_until=datetime.now(UTC) + timedelta(minutes=3),
        )
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="correct-password")
        with pytest.raises(UnauthorizedException, match="Account temporarily locked"):
            await handler.handle(cmd)

    async def test_correct_password_works_after_lockout_expires(self) -> None:
        """A previously-locked account can log in when the lockout has expired."""
        repo = StubUserRepository()
        user = _make_user(
            attempts=5,
            locked_until=datetime.now(UTC) - timedelta(minutes=1),
        )
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="correct-password")
        result = await handler.handle(cmd)

        assert result["user"].failed_login_attempts == 0
        assert result["user"].locked_until is None


class TestSuccessResetsCounter:
    async def test_successful_login_resets_failed_attempts(self) -> None:
        """A successful login resets failed_login_attempts to 0."""
        repo = StubUserRepository()
        user = _make_user(attempts=4)
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="correct-password")
        result = await handler.handle(cmd)

        assert result["user"].failed_login_attempts == 0
        assert result["user"].locked_until is None

    async def test_successful_login_clears_lockout(self) -> None:
        """A successful login while locked_out clears the lock and resets."""
        repo = StubUserRepository()
        user = _make_user(
            attempts=5,
            locked_until=datetime.now(UTC) - timedelta(minutes=1),
        )
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="correct-password")
        result = await handler.handle(cmd)

        assert result["user"].failed_login_attempts == 0
        assert result["user"].locked_until is None


class TestLockoutDoesNotLockInactiveOrBanned:
    async def test_inactive_user_blocked_before_lockout_check(self) -> None:
        """Inactive user gets deactivated message, not lockout."""
        repo = StubUserRepository()
        user = _make_user(
            attempts=5,
            locked_until=datetime.now(UTC) + timedelta(minutes=3),
            is_active=False,
        )
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="any")
        with pytest.raises(UnauthorizedException, match="deactivated"):
            await handler.handle(cmd)

    async def test_banned_user_blocked_before_lockout_check(self) -> None:
        """Banned user gets banned message, not lockout."""
        repo = StubUserRepository()
        user = _make_user(
            attempts=5,
            locked_until=datetime.now(UTC) + timedelta(minutes=3),
            is_banned=True,
        )
        repo.add_user(user)
        handler = _make_handler(repo)

        cmd = LoginUserCommand(email="test@example.com", password="any")
        with pytest.raises(UnauthorizedException, match="banned"):
            await handler.handle(cmd)
