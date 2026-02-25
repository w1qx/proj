"""Media upload and signed-URL endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.dependencies import get_current_user
from app.models.user import User
from app.services.storage import StorageService

router = APIRouter(prefix="/media", tags=["Media"])


@router.post("/upload")
async def upload_media(
    file: UploadFile = File(...),
    _user: Annotated[User, Depends(get_current_user)] = None,
):
    """Upload a media file (snapshot / clip) to S3-compatible storage."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename required")

    max_size = 100 * 1024 * 1024  # 100 MB
    content = await file.read()
    if len(content) > max_size:
        raise HTTPException(status_code=413, detail="File too large (max 100MB)")

    storage = StorageService()
    ext = file.filename.rsplit(".", 1)[-1] if "." in file.filename else "bin"
    key = f"uploads/{uuid.uuid4()}.{ext}"

    url = await storage.upload_bytes(key, content, file.content_type or "application/octet-stream")

    return {"key": key, "url": url, "size": len(content)}


@router.get("/{media_key:path}/url")
async def get_signed_url(
    media_key: str,
    _user: Annotated[User, Depends(get_current_user)],
):
    """Generate a time-limited signed URL for a media object."""
    storage = StorageService()
    url = storage.generate_presigned_url(media_key)
    return {"key": media_key, "url": url}
