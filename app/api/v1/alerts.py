"""Alert listing and acknowledgment endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.alert import Alert, AlertSeverity
from app.models.user import User
from app.schemas.alert import AlertAcknowledge, AlertResponse
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=PaginatedResponse[AlertResponse])
async def list_alerts(
    db: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    severity: str | None = None,
    drone_id: uuid.UUID | None = None,
    mission_id: uuid.UUID | None = None,
    rule_type: str | None = None,
    acknowledged: bool | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """List alerts with optional filters and pagination."""
    query = select(Alert)

    if severity:
        query = query.where(Alert.severity == AlertSeverity(severity))
    if drone_id:
        query = query.where(Alert.drone_id == drone_id)
    if mission_id:
        query = query.where(Alert.mission_id == mission_id)
    if rule_type:
        query = query.where(Alert.rule_type == rule_type)
    if acknowledged is not None:
        query = query.where(Alert.acknowledged == acknowledged)
    if date_from:
        query = query.where(Alert.created_at >= date_from)
    if date_to:
        query = query.where(Alert.created_at <= date_to)

    # Count
    count_q = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_q) or 0

    # Paginate
    query = query.order_by(Alert.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    items = result.scalars().all()

    return PaginatedResponse(
        items=[AlertResponse.model_validate(a) for a in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total else 0,
    )


@router.patch("/{alert_id}/acknowledge", response_model=AlertResponse)
async def acknowledge_alert(
    alert_id: uuid.UUID,
    body: AlertAcknowledge,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Acknowledge an alert."""
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.acknowledged = True
    alert.acknowledged_by = current_user.id
    alert.acknowledged_at = datetime.now(UTC)
    if body.notes and alert.evidence:
        alert.evidence["ack_notes"] = body.notes
    elif body.notes:
        alert.evidence = {"ack_notes": body.notes}

    await db.flush()
    await db.refresh(alert)
    return alert


@router.delete("/{alert_id}", status_code=204)
async def delete_alert(
    alert_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    _current_user: Annotated[User, Depends(get_current_user)],
):
    """Delete an alert (e.g., false positive)."""
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    await db.delete(alert)
    await db.commit()

