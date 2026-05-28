import uuid
from datetime import datetime
from enum import Enum
from sqlalchemy import Column, String, DateTime, ForeignKey, text, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from app.config import settings


class PermissionEnum(str, Enum):
    VIEW = "view"
    EDIT = "edit"
    ADMIN = "admin"

class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": settings.DB_SCHEMA} if settings.DB_SCHEMA else {}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String(255), nullable=False, unique=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    # Relationships
    created_grants = relationship(
        "Grant",
        foreign_keys="[Grant.creator_id]",
        back_populates="creator"
    )
    received_grants = relationship(
        "Grant",
        foreign_keys="[Grant.grantee_id]",
        back_populates="grantee"
    )

class Document(Base):
    __tablename__ = "documents"
    __table_args__ = {"schema": settings.DB_SCHEMA} if settings.DB_SCHEMA else {}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    # Relationships
    grants = relationship("Grant", back_populates="document", cascade="all, delete-orphan")

class Grant(Base):
    __tablename__ = "grants"
    __table_args__ = {"schema": settings.DB_SCHEMA} if settings.DB_SCHEMA else {}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # SQLite compatibility for ForeignKeys
    doc_fk = f"{settings.DB_SCHEMA}.documents.id" if settings.DB_SCHEMA else "documents.id"
    creator_fk = f"{settings.DB_SCHEMA}.users.id" if settings.DB_SCHEMA else "users.id"
    grantee_fk = f"{settings.DB_SCHEMA}.users.id" if settings.DB_SCHEMA else "users.id"

    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey(doc_fk, ondelete="CASCADE"),
        nullable=False
    )
    creator_id = Column(
        UUID(as_uuid=True),
        ForeignKey(creator_fk, ondelete="CASCADE"),
        nullable=False
    )
    grantee_id = Column(
        UUID(as_uuid=True),
        ForeignKey(grantee_fk, ondelete="CASCADE"),
        nullable=False
    )
    permission = Column(String(50), nullable=False)  # "view", "edit", "admin"
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False
    )
    revoked_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    document = relationship("Document", back_populates="grants")
    creator = relationship("User", foreign_keys=[creator_id], back_populates="created_grants")
    grantee = relationship("User", foreign_keys=[grantee_id], back_populates="received_grants")

    @property
    def is_active(self) -> bool:
        """Returns True if the grant is not revoked and not expired."""
        if self.revoked_at is not None:
            return False
        # Ensure we are comparing timezone-aware datetimes
        now = datetime.now(self.expires_at.tzinfo)
        return self.expires_at > now
