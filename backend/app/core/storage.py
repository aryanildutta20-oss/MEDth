"""Encrypted object storage abstraction (local encrypted store + S3/MinIO ready)."""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import settings
from app.core.security import decrypt_bytes_dev, encrypt_bytes_dev


class StorageService:
    def __init__(self) -> None:
        self.backend = settings.STORAGE_BACKEND
        self.base_path = Path(settings.LOCAL_STORAGE_PATH)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _safe_key(self, namespace: str, filename: str) -> str:
        ext = Path(filename).suffix.lower()
        clean_ext = ext if ext in {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".dcm", ".txt", ".json"} else ".bin"
        return f"{namespace}/{uuid.uuid4().hex}{clean_ext}"

    def put_bytes(self, namespace: str, filename: str, content: bytes) -> dict:
        key = self._safe_key(namespace, filename)
        sha256 = hashlib.sha256(content).hexdigest()
        encrypted = encrypt_bytes_dev(content)

        if self.backend == "s3":
            try:
                import boto3
                s3 = boto3.client(
                    "s3",
                    endpoint_url=settings.S3_ENDPOINT_URL,
                    aws_access_key_id=settings.S3_ACCESS_KEY,
                    aws_secret_access_key=settings.S3_SECRET_KEY,
                    region_name=settings.S3_REGION,
                )
                s3.put_object(
                    Bucket=settings.S3_BUCKET_NAME,
                    Key=key,
                    Body=encrypted,
                    ServerSideEncryption="AES256",
                )
                return {
                    "storage_key": key,
                    "storage_backend": "s3",
                    "checksum_sha256": sha256,
                    "size_bytes": len(content),
                }
            except Exception:
                # Fallback to local encrypted storage only in development
                if settings.ENVIRONMENT == "production":
                    raise

        target = self.base_path / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encrypted)
        return {
            "storage_key": key,
            "storage_backend": "local_encrypted",
            "checksum_sha256": sha256,
            "size_bytes": len(content),
        }

    def get_bytes(self, storage_key: str, storage_backend: str = "local_encrypted") -> Optional[bytes]:
        if storage_backend == "s3" and self.backend == "s3":
            try:
                import boto3
                s3 = boto3.client(
                    "s3",
                    endpoint_url=settings.S3_ENDPOINT_URL,
                    aws_access_key_id=settings.S3_ACCESS_KEY,
                    aws_secret_access_key=settings.S3_SECRET_KEY,
                    region_name=settings.S3_REGION,
                )
                obj = s3.get_object(Bucket=settings.S3_BUCKET_NAME, Key=storage_key)
                return decrypt_bytes_dev(obj["Body"].read())
            except Exception:
                if settings.ENVIRONMENT == "production":
                    raise

        target = self.base_path / storage_key
        # Prevent path traversal
        try:
            target.resolve().relative_to(self.base_path.resolve())
        except ValueError:
            return None
        if not target.exists():
            return None
        return decrypt_bytes_dev(target.read_bytes())

    def delete_object(self, storage_key: str) -> bool:
        target = self.base_path / storage_key
        try:
            target.resolve().relative_to(self.base_path.resolve())
        except ValueError:
            return False
        if target.exists():
            os.remove(target)
            return True
        return False


storage = StorageService()
