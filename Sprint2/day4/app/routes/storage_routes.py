import urllib.parse
from typing import List, Optional
from fastapi import APIRouter, File, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from app.schemas.storage_schemas import (
    FileDeleteResponse,
    FileItemResponse,
    FileUploadResponse,
    PresignedDownloadUrlResponse,
    PresignedUrlsRequest,
    PresignedUrlsResponse,
)
from app.services.storage_service import storage_service

router = APIRouter(prefix="/files", tags=["Storage"])


@router.post(
    "/presigned-urls",
    response_model=PresignedUrlsResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate presigned S3 URLs for both upload (PUT) and download (GET)",
)
async def create_presigned_urls(
    payload: PresignedUrlsRequest,
) -> PresignedUrlsResponse:
    """Generates both upload_url (put_object) and download_url (get_object) for S3."""
    result = await storage_service.generate_presigned_urls(
        filename=payload.filename,
        content_type=payload.content_type,
        expires_in=payload.expires_in,
    )
    return PresignedUrlsResponse(**result)


@router.get(
    "/presigned-download/{file_id:path}",
    response_model=PresignedDownloadUrlResponse,
    summary="Generate presigned S3 download URL (GET) for an existing file",
)
@router.get(
    "/{file_id:path}/presigned-url",
    response_model=PresignedDownloadUrlResponse,
    include_in_schema=False,
)
async def get_presigned_download_url(
    file_id: str,
    expires_in: int = Query(3600, ge=60, le=604800, description="URL expiration in seconds"),
) -> PresignedDownloadUrlResponse:
    """Generates a presigned download URL (get_object) for an existing file in S3."""
    clean_id = urllib.parse.unquote(file_id)
    result = await storage_service.generate_presigned_download_url(
        file_id=clean_id,
        expires_in=expires_in,
    )
    return PresignedDownloadUrlResponse(**result)


@router.post(
    "/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a file to S3 storage via multipart form data",
)
@router.post(
    "",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def upload_file(
    file: UploadFile = File(..., description="Multipart file to upload"),
) -> FileUploadResponse:
    """Uploads a file to S3 using the centralized StorageService.

    Generates a unique, stable file identifier and returns file metadata.
    """
    file_bytes = await file.read()
    filename = file.filename or "uploaded_file"
    content_type = file.content_type or "application/octet-stream"

    result = await storage_service.upload_file(
        file_bytes=file_bytes,
        filename=filename,
        content_type=content_type,
    )
    return FileUploadResponse(**result)


@router.get(
    "",
    response_model=List[FileItemResponse],
    summary="List stored files under a prefix with pagination support",
)
async def list_files(
    prefix: str = Query("", description="Optional S3 key prefix filter"),
) -> List[FileItemResponse]:
    """Lists files in S3 storage filtered by key prefix."""
    files = await storage_service.list_files(prefix=prefix)
    return [FileItemResponse(**item) for item in files]


@router.get(
    "/{file_id:path}",
    summary="Retrieve and stream a stored file by its identifier",
)
async def get_file(
    file_id: str,
    download: bool = Query(True, description="Whether to trigger file download (attachment) or browser preview (inline)"),
) -> StreamingResponse:
    """Retrieves a stored file by unique file identifier and streams it back."""
    clean_id = urllib.parse.unquote(file_id)
    file_info, stream = await storage_service.get_file_stream(file_id=clean_id)

    # Encode filename for Content-Disposition header
    safe_filename = urllib.parse.quote(file_info["filename"])
    disposition = "attachment" if download else "inline"
    headers = {
        "Content-Disposition": f'{disposition}; filename="{safe_filename}"; filename*=UTF-8\'\'{safe_filename}',
    }
    if file_info.get("size"):
        headers["Content-Length"] = str(file_info["size"])

    return StreamingResponse(
        stream,
        media_type=file_info["content_type"],
        headers=headers,
    )


@router.delete(
    "/{file_id:path}",
    response_model=FileDeleteResponse,
    summary="Delete a stored file by its identifier",
)
async def delete_file(
    file_id: str,
) -> FileDeleteResponse:
    """Deletes a stored file from S3 storage using its identifier."""
    clean_id = urllib.parse.unquote(file_id)
    result = await storage_service.delete_file(file_id=clean_id)
    return FileDeleteResponse(**result)

