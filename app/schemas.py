from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, field_validator
from app.models import PermissionEnum

class UserResponse(BaseModel):
    id: UUID
    username: str
    created_at: datetime

    model_config = {
        "from_attributes": True
    }

class DocumentResponse(BaseModel):
    id: UUID
    title: str
    created_at: datetime

    model_config = {
        "from_attributes": True
    }

class GrantBase(BaseModel):
    document_id: UUID
    grantee_id: UUID
    permission: PermissionEnum
    expires_at: datetime

class GrantCreate(GrantBase):
    @field_validator("expires_at")
    @classmethod
    def validate_expiry(cls, v: datetime) -> datetime:
        # Convert naive datetime to timezone-aware UTC
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        
        now = datetime.now(timezone.utc)
        # Check if the expiry is at least 1 minute in the future
        if v < now + timedelta(minutes=1):
            raise ValueError("Expiry must be at least 1 minute in the future")
        return v

class GrantResponse(BaseModel):
    id: UUID
    document_id: UUID
    creator_id: UUID
    grantee_id: UUID
    permission: str
    created_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    is_active: bool

    model_config = {
        "from_attributes": True
    }

class GrantStatusResponse(BaseModel):
    grant_id: UUID
    is_active: bool
    permission: Optional[str] = None
    time_remaining_seconds: Optional[float] = None
