from typing import Optional
from pydantic import BaseModel


class FileUploadResponse(BaseModel):
    file_id: str
    key: str
    filename: str
    content_type: str
    size: int


class FileItemResponse(BaseModel):
    file_id: str
    key: str
    filename: str
    size: int
    last_modified: Optional[str] = None


class FileDeleteResponse(BaseModel):
    file_id: str
    key: str
    deleted: bool


class PresignedUrlsRequest(BaseModel):
    filename: str
    content_type: str = "application/octet-stream"
    expires_in: int = 3600


class PresignedUrlsResponse(BaseModel):
    file_id: str
    key: str
    filename: str
    content_type: str
    upload_url: str
    download_url: str
    expires_in: int


class PresignedDownloadUrlResponse(BaseModel):
    file_id: str
    key: str
    download_url: str
    expires_in: int


