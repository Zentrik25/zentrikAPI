from __future__ import annotations

import uuid

import pytest

from app.modules.tenants.domain.entities import Workspace, WorkspaceStatus
from app.modules.tenants.domain.policies import (
    ensure_mutable,
    ensure_owner,
    normalize_slug,
    validate_name,
    validate_slug,
    validate_status_transition,
)


def _workspace(
    *,
    owner_user_id: uuid.UUID | None = None,
    status: WorkspaceStatus = WorkspaceStatus.ACTIVE,
) -> Workspace:
    return Workspace(
        id=uuid.uuid4(),
        name="Acme",
        slug="acme",
        owner_user_id=owner_user_id or uuid.uuid4(),
        status=status,
    )


@pytest.mark.unit
class TestSlugNormalization:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("Acme Inc.", "acme-inc"),
            ("  Acme  ", "acme"),
            ("Multi   Spaces", "multi-spaces"),
            ("UPPER_case_thing", "upper-case-thing"),
            ("---weird---", "weird"),
            ("Café & Co", "caf-co"),
        ],
    )
    def test_normalize_slug(self, raw: str, expected: str) -> None:
        assert normalize_slug(raw) == expected


@pytest.mark.unit
class TestValidateSlug:
    @pytest.mark.parametrize("slug", ["acme", "acme-inc", "team-42", "abc"])
    def test_accepts_valid(self, slug: str) -> None:
        validate_slug(slug)  # does not raise

    @pytest.mark.parametrize(
        "slug",
        [
            "ab",                       # too short
            "a" * 51,                   # too long
            "-acme",                    # leading dash
            "acme-",                    # trailing dash
            "Acme",                     # uppercase
            "acme_inc",                 # underscore
            "acme inc",                 # space
        ],
    )
    def test_rejects_invalid(self, slug: str) -> None:
        with pytest.raises(ValueError):
            validate_slug(slug)


@pytest.mark.unit
class TestValidateName:
    def test_accepts_valid(self) -> None:
        validate_name("Acme Inc.")

    def test_rejects_empty(self) -> None:
        with pytest.raises(ValueError):
            validate_name("   ")

    def test_rejects_too_long(self) -> None:
        with pytest.raises(ValueError):
            validate_name("x" * 101)


@pytest.mark.unit
class TestStatusTransitions:
    @pytest.mark.parametrize(
        "current,target",
        [
            (WorkspaceStatus.PROVISIONING, WorkspaceStatus.ACTIVE),
            (WorkspaceStatus.PROVISIONING, WorkspaceStatus.ARCHIVED),
            (WorkspaceStatus.ACTIVE, WorkspaceStatus.SUSPENDED),
            (WorkspaceStatus.ACTIVE, WorkspaceStatus.ARCHIVED),
            (WorkspaceStatus.SUSPENDED, WorkspaceStatus.ACTIVE),
            (WorkspaceStatus.SUSPENDED, WorkspaceStatus.ARCHIVED),
        ],
    )
    def test_allowed(
        self, current: WorkspaceStatus, target: WorkspaceStatus
    ) -> None:
        validate_status_transition(current, target)

    @pytest.mark.parametrize(
        "current,target",
        [
            (WorkspaceStatus.ARCHIVED, WorkspaceStatus.ACTIVE),
            (WorkspaceStatus.ARCHIVED, WorkspaceStatus.SUSPENDED),
            (WorkspaceStatus.ARCHIVED, WorkspaceStatus.PROVISIONING),
            (WorkspaceStatus.ACTIVE, WorkspaceStatus.PROVISIONING),
            (WorkspaceStatus.SUSPENDED, WorkspaceStatus.PROVISIONING),
        ],
    )
    def test_forbidden(
        self, current: WorkspaceStatus, target: WorkspaceStatus
    ) -> None:
        with pytest.raises(ValueError):
            validate_status_transition(current, target)

    def test_self_transition_is_noop(self) -> None:
        validate_status_transition(WorkspaceStatus.ACTIVE, WorkspaceStatus.ACTIVE)


@pytest.mark.unit
class TestOwnership:
    def test_owner_passes(self) -> None:
        owner_id = uuid.uuid4()
        workspace = _workspace(owner_user_id=owner_id)
        ensure_owner(workspace, owner_id)

    def test_non_owner_raises(self) -> None:
        workspace = _workspace()
        with pytest.raises(PermissionError):
            ensure_owner(workspace, uuid.uuid4())

    def test_active_is_mutable(self) -> None:
        ensure_mutable(_workspace(status=WorkspaceStatus.ACTIVE))

    def test_suspended_is_mutable(self) -> None:
        ensure_mutable(_workspace(status=WorkspaceStatus.SUSPENDED))

    def test_archived_is_immutable(self) -> None:
        with pytest.raises(PermissionError):
            ensure_mutable(_workspace(status=WorkspaceStatus.ARCHIVED))
