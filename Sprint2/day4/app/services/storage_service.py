import asyncio
import logging
import re
import urllib.parse
import uuid
from typing import Any, AsyncIterator, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError

from app.config import settings
from app.exceptions.domain_exceptions import (
    StorageBucketNotFoundError,
    StorageError,
    StorageFileNotFoundError,
)

logger = logging.getLogger("storage_service")


class StorageService:
    """Centralized service managing all S3 storage interactions.

    Encapsulates all boto3 operations and provides an asynchronous interface
    for FastAPI route handlers using asyncio.to_thread.
    """

    def __init__(
        self,
        bucket_name: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        region_name: Optional[str] = None,
        access_key_id: Optional[str] = None,
        secret_access_key: Optional[str] = None,
    ) -> None:
        self.bucket_name = bucket_name or settings.s3_bucket_name
        self.endpoint_url = (
            endpoint_url
            or settings.aws_s3_endpoint_url
            or settings.aws_secrets_endpoint_url
            or "http://localhost:4566"
        )
        self.region_name = region_name or settings.aws_region or "us-east-1"
        self.access_key_id = access_key_id or settings.aws_access_key_id or "test"
        self.secret_access_key = secret_access_key or settings.aws_secret_access_key or "test"
        self._s3_client: Optional[Any] = None

    @property
    def s3_client(self) -> Any:
        if self._s3_client is None:
            client_kwargs: Dict[str, Any] = {
                "region_name": self.region_name,
                "aws_access_key_id": self.access_key_id,
                "aws_secret_access_key": self.secret_access_key,
            }
            if self.endpoint_url:
                client_kwargs["endpoint_url"] = self.endpoint_url

            self._s3_client = boto3.client("s3", **client_kwargs)
            self._ensure_bucket()
        return self._s3_client

    def _ensure_bucket(self) -> None:
        """Ensures that the target bucket exists, creating it if needed."""
        try:
            self._s3_client.head_bucket(Bucket=self.bucket_name)
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code in ("404", "NoSuchBucket"):
                try:
                    self._s3_client.create_bucket(Bucket=self.bucket_name)
                    logger.info("Created S3 bucket '%s'", self.bucket_name)
                except Exception as ce:
                    logger.warning("Could not create bucket '%s': %s", self.bucket_name, ce)
            else:
                logger.warning("Bucket '%s' check returned code: %s", self.bucket_name, code)
        except Exception as e:
            logger.warning("Error verifying bucket '%s': %s", self.bucket_name, str(e))

    def _resolve_key(self, file_id: str) -> str:
        """Resolves a unique file identifier to its actual S3 object key.

        Supports keys with prefix 'uploads/{file_id}/{filename}', direct
        'uploads/{file_id}', or full key paths (including URL-encoded paths).
        """
        clean_id = urllib.parse.unquote(file_id).strip()

        # 1. If clean_id exists directly in S3 as an exact key
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=clean_id)
            return clean_id
        except ClientError:
            pass

        # 2. Check without leading slash if present
        stripped_key = clean_id.lstrip("/")
        if stripped_key and stripped_key != clean_id:
            try:
                self.s3_client.head_object(Bucket=self.bucket_name, Key=stripped_key)
                return stripped_key
            except ClientError:
                pass

        target_id = stripped_key or clean_id

        # 3. Check by prefix 'uploads/{target_id}/'
        prefix = f"uploads/{target_id}/"
        try:
            resp = self.s3_client.list_objects_v2(
                Bucket=self.bucket_name,
                Prefix=prefix,
                MaxKeys=1,
            )
            contents = resp.get("Contents", [])
            if contents:
                return contents[0]["Key"]
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e
            raise StorageError(f"Storage listing failed while resolving '{file_id}': {e}") from e

        # 4. Check direct key uploads/{target_id}
        direct_key = f"uploads/{target_id}"
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=direct_key)
            return direct_key
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e

        # 5. Check original raw file_id if different from clean_id
        if file_id != clean_id:
            try:
                self.s3_client.head_object(Bucket=self.bucket_name, Key=file_id)
                return file_id
            except ClientError:
                pass

        raise StorageFileNotFoundError(file_id=file_id)

    # ---------------------------------------------------------
    # Synchronous Worker Methods (invoked via asyncio.to_thread)
    # ---------------------------------------------------------

    def _sync_upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        content_type: str = "application/octet-stream",
    ) -> Dict[str, Any]:
        file_id = str(uuid.uuid4())
        safe_filename = re.sub(r"[^a-zA-Z0-9_.-]", "_", filename).strip("._") or "file"
        key = f"uploads/{file_id}/{safe_filename}"

        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=file_bytes,
                ContentType=content_type,
                Metadata={
                    "original-filename": filename,
                    "file-id": file_id,
                },
            )
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e
            raise StorageError(f"Failed to upload file '{filename}': {e}") from e
        except EndpointConnectionError as e:
            raise StorageError(f"Cannot connect to S3 endpoint: {e}") from e

        return {
            "file_id": file_id,
            "key": key,
            "filename": filename,
            "content_type": content_type,
            "size": len(file_bytes),
        }

    def _sync_get_file(self, file_id: str) -> Dict[str, Any]:
        key = self._resolve_key(file_id)
        try:
            response = self.s3_client.get_object(Bucket=self.bucket_name, Key=key)
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code in ("NoSuchKey", "404"):
                raise StorageFileNotFoundError(file_id=file_id) from e
            elif code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e
            raise StorageError(f"Failed to retrieve file '{file_id}': {e}") from e
        except EndpointConnectionError as e:
            raise StorageError(f"Cannot connect to S3 endpoint: {e}") from e

        metadata = response.get("Metadata", {})
        original_filename = (
            metadata.get("original-filename")
            or (key.split("/")[-1] if "/" in key else file_id)
        )
        content_type = response.get("ContentType") or "application/octet-stream"
        size = response.get("ContentLength", 0)

        return {
            "file_id": file_id,
            "key": key,
            "filename": original_filename,
            "content_type": content_type,
            "size": size,
            "body": response["Body"],
        }

    def _sync_list_files(self, prefix: str = "") -> List[Dict[str, Any]]:
        try:
            paginator = self.s3_client.get_paginator("list_objects_v2")
            page_iterator = paginator.paginate(
                Bucket=self.bucket_name,
                Prefix=prefix,
            )

            files: List[Dict[str, Any]] = []
            for page in page_iterator:
                for item in page.get("Contents", []):
                    key = item.get("Key", "")
                    if key.endswith("/"):
                        continue

                    parts = key.split("/")
                    if len(parts) >= 3 and parts[0] == "uploads":
                        file_id = parts[1]
                        filename = parts[2]
                    elif len(parts) == 2 and parts[0] == "uploads":
                        file_id = parts[1]
                        filename = parts[1]
                    else:
                        file_id = key
                        filename = parts[-1]

                    last_mod = item.get("LastModified")
                    files.append({
                        "file_id": file_id,
                        "key": key,
                        "filename": filename,
                        "size": item.get("Size", 0),
                        "last_modified": last_mod.isoformat() if last_mod else None,
                    })

            return files
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e
            raise StorageError(f"Failed to list files with prefix '{prefix}': {e}") from e
        except EndpointConnectionError as e:
            raise StorageError(f"Cannot connect to S3 endpoint: {e}") from e

    def _sync_delete_file(self, file_id: str) -> Dict[str, Any]:
        key = self._resolve_key(file_id)
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)
            return {"file_id": file_id, "key": key, "deleted": True}
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code in ("NoSuchKey", "404"):
                raise StorageFileNotFoundError(file_id=file_id) from e
            elif code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e
            raise StorageError(f"Failed to delete file '{file_id}': {e}") from e
        except EndpointConnectionError as e:
            raise StorageError(f"Cannot connect to S3 endpoint: {e}") from e

    def _sync_generate_presigned_urls(
        self,
        filename: str,
        content_type: str = "application/octet-stream",
        expires_in: int = 3600,
    ) -> Dict[str, Any]:
        file_id = str(uuid.uuid4())
        safe_filename = re.sub(r"[^a-zA-Z0-9_.-]", "_", filename).strip("._") or "file"
        key = f"uploads/{file_id}/{safe_filename}"

        try:
            upload_url = self.s3_client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": key,
                    "ContentType": content_type,
                },
                ExpiresIn=expires_in,
            )

            download_url = self.s3_client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": key,
                },
                ExpiresIn=expires_in,
            )
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e
            raise StorageError(f"Failed to generate presigned URLs for '{filename}': {e}") from e
        except EndpointConnectionError as e:
            raise StorageError(f"Cannot connect to S3 endpoint: {e}") from e

        return {
            "file_id": file_id,
            "key": key,
            "filename": filename,
            "content_type": content_type,
            "upload_url": upload_url,
            "download_url": download_url,
            "expires_in": expires_in,
        }

    def _sync_generate_presigned_download_url(
        self,
        file_id: str,
        expires_in: int = 3600,
    ) -> Dict[str, Any]:
        key = self._resolve_key(file_id)
        try:
            download_url = self.s3_client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": key,
                },
                ExpiresIn=expires_in,
            )
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code == "NoSuchBucket":
                raise StorageBucketNotFoundError(bucket_name=self.bucket_name) from e
            raise StorageError(f"Failed to generate presigned download URL for '{file_id}': {e}") from e
        except EndpointConnectionError as e:
            raise StorageError(f"Cannot connect to S3 endpoint: {e}") from e

        return {
            "file_id": file_id,
            "key": key,
            "download_url": download_url,
            "expires_in": expires_in,
        }

    # ---------------------------------------------------------
    # Asynchronous Public Interface (FastAPI routes invoke these)
    # ---------------------------------------------------------

    async def upload_file(
        self,
        file_bytes: bytes,
        filename: str,
        content_type: str = "application/octet-stream",
    ) -> Dict[str, Any]:
        return await asyncio.to_thread(
            self._sync_upload_file, file_bytes, filename, content_type
        )

    async def get_file(self, file_id: str) -> Dict[str, Any]:
        return await asyncio.to_thread(self._sync_get_file, file_id)

    async def get_file_stream(self, file_id: str) -> tuple[Dict[str, Any], AsyncIterator[bytes]]:
        file_info = await self.get_file(file_id)
        body = file_info.pop("body")

        async def stream_generator(chunk_size: int = 65536) -> AsyncIterator[bytes]:
            try:
                while True:
                    chunk = await asyncio.to_thread(body.read, chunk_size)
                    if not chunk:
                        break
                    yield chunk
            finally:
                await asyncio.to_thread(body.close)

        return file_info, stream_generator()

    async def list_files(self, prefix: str = "") -> List[Dict[str, Any]]:
        return await asyncio.to_thread(self._sync_list_files, prefix)

    async def delete_file(self, file_id: str) -> Dict[str, Any]:
        return await asyncio.to_thread(self._sync_delete_file, file_id)

    async def generate_presigned_urls(
        self,
        filename: str,
        content_type: str = "application/octet-stream",
        expires_in: int = 3600,
    ) -> Dict[str, Any]:
        return await asyncio.to_thread(
            self._sync_generate_presigned_urls, filename, content_type, expires_in
        )

    async def generate_presigned_download_url(
        self,
        file_id: str,
        expires_in: int = 3600,
    ) -> Dict[str, Any]:
        return await asyncio.to_thread(
            self._sync_generate_presigned_download_url, file_id, expires_in
        )


# Singleton instance for dependency injection across routes
storage_service = StorageService()

