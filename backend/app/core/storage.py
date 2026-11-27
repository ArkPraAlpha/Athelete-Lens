"""Media storage abstraction: LocalStorageBackend (dev) and S3StorageBackend (production/RustFS/Garage/AWS)."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Protocol

from app.core.config import settings


class StorageBackend(Protocol):
    def save_bytes(self, relative_key: str, data: bytes) -> str: ...
    def resolve_local_path(self, uri: str) -> Path: ...
    def delete_uri(self, uri: str) -> bool: ...


class LocalStorageBackend:
    def __init__(self, root_dir: Path | None = None) -> None:
        self.root = (root_dir or settings.media_root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def save_bytes(self, relative_key: str, data: bytes) -> str:
        safe_key = relative_key.lstrip("/")
        target = (self.root / safe_key).resolve()
        if not str(target).startswith(str(self.root)):
            raise ValueError("Path traversal outside media root is prohibited.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return f"local://{safe_key}"

    def resolve_local_path(self, uri: str) -> Path:
        if uri.startswith("local://"):
            rel = uri[len("local://") :]
            return (self.root / rel).resolve()
        return Path(uri).resolve()

    def delete_uri(self, uri: str) -> bool:
        try:
            p = self.resolve_local_path(uri)
            if p.is_file() and str(p).startswith(str(self.root)):
                p.unlink()
                return True
            return False
        except Exception:
            return False


class S3StorageBackend:
    """S3-compatible object storage backend (AWS S3, RustFS, Garage, MinIO)."""

    def __init__(self) -> None:
        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError("Install boto3 (`pip install boto3`) to use STORAGE_BACKEND=s3.") from exc

        self.bucket = settings.s3_bucket
        self.client = boto3.client("s3", endpoint_url=settings.s3_endpoint or None)
        self.root = settings.media_root

    def save_bytes(self, relative_key: str, data: bytes) -> str:
        key = relative_key.lstrip("/")
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)
        return f"s3://{self.bucket}/{key}"

    def resolve_local_path(self, uri: str) -> Path:
        if not uri.startswith("s3://"):
            return Path(uri).resolve()
        without_scheme = uri[len("s3://") :]
        bucket, key = without_scheme.split("/", 1)
        tmp = Path(tempfile.gettempdir()) / "athletelens_s3_cache" / key
        tmp.parent.mkdir(parents=True, exist_ok=True)
        self.client.download_file(bucket, key, str(tmp))
        return tmp

    def delete_uri(self, uri: str) -> bool:
        if not uri.startswith("s3://"):
            return False
        without_scheme = uri[len("s3://") :]
        bucket, key = without_scheme.split("/", 1)
        self.client.delete_object(Bucket=bucket, Key=key)
        return True


def get_storage() -> StorageBackend:
    if settings.storage_backend.lower() == "s3":
        return S3StorageBackend()
    return LocalStorageBackend()
