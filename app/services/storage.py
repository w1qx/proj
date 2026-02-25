"""S3-compatible storage service for media uploads and signed URLs."""

from __future__ import annotations

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class StorageService:
    """Wrapper around S3-compatible storage (AWS S3, MinIO, etc.)."""

    def __init__(self):
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            region_name=settings.s3_region,
            config=BotoConfig(signature_version="s3v4"),
        )
        self._bucket = settings.s3_bucket_name

    async def upload_bytes(
        self,
        key: str,
        data: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload bytes to S3 and return the object URL."""
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
            return f"{settings.s3_endpoint_url}/{self._bucket}/{key}"
        except ClientError as e:
            logger.error("s3_upload_error", key=key, error=str(e))
            raise

    def generate_presigned_url(
        self,
        key: str,
        expiry: int | None = None,
        method: str = "get_object",
    ) -> str:
        """Generate a time-limited signed URL for a media object."""
        try:
            return self._client.generate_presigned_url(
                method,
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expiry or settings.s3_presigned_url_expiry,
            )
        except ClientError as e:
            logger.error("s3_presign_error", key=key, error=str(e))
            raise

    def generate_upload_url(self, key: str, content_type: str = "application/octet-stream") -> dict:
        """Generate a presigned POST for direct client uploads."""
        try:
            return self._client.generate_presigned_post(
                Bucket=self._bucket,
                Key=key,
                Fields={"Content-Type": content_type},
                Conditions=[
                    {"Content-Type": content_type},
                    ["content-length-range", 1, 100 * 1024 * 1024],
                ],
                ExpiresIn=settings.s3_presigned_url_expiry,
            )
        except ClientError as e:
            logger.error("s3_presign_post_error", key=key, error=str(e))
            raise
