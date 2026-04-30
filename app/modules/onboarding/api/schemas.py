from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.onboarding.domain.entities import OnboardingState


class StartOnboardingRequest(BaseModel):
    workspace_id: uuid.UUID = Field(...)
    redirect_uri: str | None = Field(default=None, min_length=1, max_length=512)


class CompleteOnboardingRequest(BaseModel):
    state_token: str = Field(..., min_length=10, max_length=128)
    code: str = Field(..., min_length=1, max_length=2048)
    redirect_uri: str = Field(..., min_length=1, max_length=512)
    phone_number_id: str = Field(..., min_length=1, max_length=64)


class OnboardingSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    state: OnboardingState
    state_token: str
    expires_at: datetime
    waba_id: str | None
    business_id: str | None
    phone_number_id: str | None
    error_code: str | None
    error_message: str | None
    created_at: datetime | None
    updated_at: datetime | None


class OnboardingStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    state: OnboardingState
    waba_id: str | None
    business_id: str | None
    phone_number_id: str | None
    error_code: str | None
    error_message: str | None
    expires_at: datetime
    created_at: datetime | None
    updated_at: datetime | None


class MetaOAuthUrlResponse(BaseModel):
    url: str
