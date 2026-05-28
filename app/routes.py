from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID
import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select, or_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Grant, User, Document
from app.schemas import (
    GrantCreate,
    GrantResponse,
    GrantStatusResponse,
    UserResponse,
    DocumentResponse
)

# Initialize structured logger
logger = structlog.get_logger()

router = APIRouter(prefix="/grants", tags=["grants"])

@router.get("/summary", status_code=status.HTTP_200_OK)
async def get_grant_summary(db: AsyncSession = Depends(get_db)):
    """
    Bonus Endpoint: Returns a high-level summary of all grants in the system.
    """
    logger.info("fetching_grant_summary")
    now = datetime.now(timezone.utc)

    # 1. Total counts
    total_query = select(func.count(Grant.id))
    total_res = await db.execute(total_query)
    total_count = total_res.scalar() or 0

    # 2. Active counts (not revoked and not expired)
    active_query = select(func.count(Grant.id)).where(
        Grant.revoked_at.is_(None),
        Grant.expires_at > now
    )
    active_res = await db.execute(active_query)
    active_count = active_res.scalar() or 0

    # 3. Counts by permission
    perm_query = select(Grant.permission, func.count(Grant.id)).group_by(Grant.permission)
    perm_res = await db.execute(perm_query)
    perm_counts = {row[0]: row[1] for row in perm_res.all()}

    summary = {
        "total_grants": total_count,
        "active_grants": active_count,
        "inactive_grants": total_count - active_count,
        "grants_by_permission": {
            "view": perm_counts.get("view", 0),
            "edit": perm_counts.get("edit", 0),
            "admin": perm_counts.get("admin", 0),
        }
    }
    logger.info("grant_summary_fetched", total=total_count, active=active_count)
    return summary

@router.post("", response_model=GrantResponse, status_code=status.HTTP_201_CREATED)
async def create_grant(
    grant_data: GrantCreate,
    x_user_id: UUID = Header(..., alias="X-User-ID"),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new document access grant.
    Requires 'X-User-ID' header representing the creator.
    """
    logger.info(
        "create_grant_request",
        creator_id=str(x_user_id),
        grantee_id=str(grant_data.grantee_id),
        document_id=str(grant_data.document_id),
        permission=grant_data.permission
    )

    now = datetime.now(timezone.utc)

    # Validate that the creator exists
    creator_res = await db.execute(select(User).where(User.id == x_user_id))
    creator = creator_res.scalar_one_or_none()
    if not creator:
        logger.warning("grant_creator_not_found", creator_id=str(x_user_id))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Creator user not found"
        )

    # Validate that the grantee exists
    grantee_res = await db.execute(select(User).where(User.id == grant_data.grantee_id))
    grantee = grantee_res.scalar_one_or_none()
    if not grantee:
        logger.warning("grant_grantee_not_found", grantee_id=str(grant_data.grantee_id))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Grantee user not found"
        )

    # Validate that the document exists
    doc_res = await db.execute(select(Document).where(Document.id == grant_data.document_id))
    doc = doc_res.scalar_one_or_none()
    if not doc:
        logger.warning("grant_document_not_found", document_id=str(grant_data.document_id))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document not found"
        )

    # Rule 2: Only one active grant per grantee/document pair.
    # Check if an active (non-revoked & non-expired) grant already exists
    active_query = select(Grant).where(
        Grant.grantee_id == grant_data.grantee_id,
        Grant.document_id == grant_data.document_id,
        Grant.revoked_at.is_(None),
        Grant.expires_at > now
    )
    active_res = await db.execute(active_query)
    existing_active = active_res.scalar_one_or_none()

    if existing_active:
        logger.warning(
            "active_grant_already_exists",
            grantee_id=str(grant_data.grantee_id),
            document_id=str(grant_data.document_id),
            existing_grant_id=str(existing_active.id)
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only one active grant is allowed per grantee/document pair"
        )

    # Expiry timezone normalization (ensure stored as UTC or timezone aware)
    expiry = grant_data.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    # Create the grant
    db_grant = Grant(
        document_id=grant_data.document_id,
        creator_id=x_user_id,
        grantee_id=grant_data.grantee_id,
        permission=grant_data.permission.value,
        expires_at=expiry,
        created_at=now
    )
    db.add(db_grant)
    await db.flush()  # Populates id

    logger.info("grant_created_successfully", grant_id=str(db_grant.id))
    return db_grant

@router.get("", response_model=List[GrantResponse], status_code=status.HTTP_200_OK)
async def list_grants(
    grantee_id: Optional[UUID] = Query(None),
    document_id: Optional[UUID] = Query(None),
    creator_id: Optional[UUID] = Query(None),
    is_active: Optional[bool] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """
    List all grants, optionally filtering by grantee, document, creator, or active status.
    """
    logger.info(
        "list_grants_request",
        grantee_id=str(grantee_id) if grantee_id else None,
        document_id=str(document_id) if document_id else None,
        creator_id=str(creator_id) if creator_id else None,
        is_active=is_active
    )

    query = select(Grant)

    if grantee_id:
        query = query.where(Grant.grantee_id == grantee_id)
    if document_id:
        query = query.where(Grant.document_id == document_id)
    if creator_id:
        query = query.where(Grant.creator_id == creator_id)

    if is_active is not None:
        now = datetime.now(timezone.utc)
        if is_active:
            # Not revoked and not expired
            query = query.where(
                Grant.revoked_at.is_(None),
                Grant.expires_at > now
            )
        else:
            # Revoked or expired
            query = query.where(
                or_(
                    Grant.revoked_at.is_not(None),
                    Grant.expires_at <= now
                )
            )

    res = await db.execute(query)
    grants = res.scalars().all()
    logger.info("grants_listed", count=len(grants))
    return grants

@router.get("/{grant_id}", response_model=GrantResponse, status_code=status.HTTP_200_OK)
async def get_grant(
    grant_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve details of a single grant.
    """
    logger.info("get_grant_request", grant_id=str(grant_id))

    res = await db.execute(select(Grant).where(Grant.id == grant_id))
    grant = res.scalar_one_or_none()

    if not grant:
        logger.warning("grant_not_found", grant_id=str(grant_id))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grant not found"
        )

    logger.info("grant_retrieved", grant_id=str(grant_id))
    return grant

@router.delete("/{grant_id}", response_model=GrantResponse, status_code=status.HTTP_200_OK)
async def revoke_grant(
    grant_id: UUID,
    x_user_id: UUID = Header(..., alias="X-User-ID"),
    db: AsyncSession = Depends(get_db)
):
    """
    Revoke an active grant.
    Requires 'X-User-ID' header representing the caller. Only the creator can revoke.
    """
    logger.info("revoke_grant_request", grant_id=str(grant_id), caller_id=str(x_user_id))

    res = await db.execute(select(Grant).where(Grant.id == grant_id))
    grant = res.scalar_one_or_none()

    if not grant:
        logger.warning("grant_not_found_for_revocation", grant_id=str(grant_id))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grant not found"
        )

    # Rule 3: Only the creator can revoke a grant
    if grant.creator_id != x_user_id:
        logger.warning(
            "revocation_unauthorized",
            grant_id=str(grant_id),
            creator_id=str(grant.creator_id),
            caller_id=str(x_user_id)
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the creator of the grant is authorized to revoke it"
        )

    now = datetime.now(timezone.utc)

    # Normalize expires_at timezone for portable comparison
    expires_at_utc = grant.expires_at
    if expires_at_utc.tzinfo is None:
        expires_at_utc = expires_at_utc.replace(tzinfo=timezone.utc)

    # Rule 4: Cannot revoke already-revoked or expired grants
    if grant.revoked_at is not None:
        logger.warning("revocation_failed_already_revoked", grant_id=str(grant_id))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revoke an already-revoked grant"
        )

    if expires_at_utc <= now:
        logger.warning("revocation_failed_already_expired", grant_id=str(grant_id))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revoke an expired grant"
        )

    # Perform revocation
    grant.revoked_at = now
    await db.flush()

    logger.info("grant_revoked_successfully", grant_id=str(grant_id))
    return grant

@router.get("/{grant_id}/check", response_model=GrantStatusResponse, status_code=status.HTTP_200_OK)
async def check_grant_status(
    grant_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Check the current status of a grant.
    """
    logger.info("check_grant_status_request", grant_id=str(grant_id))

    res = await db.execute(select(Grant).where(Grant.id == grant_id))
    grant = res.scalar_one_or_none()

    if not grant:
        logger.warning("grant_not_found_for_status_check", grant_id=str(grant_id))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grant not found"
        )

    now = datetime.now(timezone.utc)

    # Normalize expires_at timezone for portable comparison
    expires_at_utc = grant.expires_at
    if expires_at_utc.tzinfo is None:
        expires_at_utc = expires_at_utc.replace(tzinfo=timezone.utc)

    # Calculate status details
    is_active = (grant.revoked_at is None) and (expires_at_utc > now)

    time_remaining = None
    if is_active:
        time_remaining = (expires_at_utc - now).total_seconds()
        # Bound at 0 just in case of millisecond race conditions
        time_remaining = max(0.0, time_remaining)

    logger.info(
        "grant_status_checked",
        grant_id=str(grant_id),
        is_active=is_active,
        time_remaining_seconds=time_remaining
    )

    return GrantStatusResponse(
        grant_id=grant.id,
        is_active=is_active,
        permission=grant.permission if is_active else None,
        time_remaining_seconds=time_remaining
    )
