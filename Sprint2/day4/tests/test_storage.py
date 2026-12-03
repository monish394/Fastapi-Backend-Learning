import io
import pytest
import httpx
from app.exceptions.domain_exceptions import (
    StorageBucketNotFoundError,
    StorageFileNotFoundError,
)
from app.services.storage_service import StorageService, storage_service


@pytest.mark.asyncio
async def test_storage_service_upload_and_get(async_client: httpx.AsyncClient):
    """Test file upload and retrieval through the API."""
    content = b"Sample movie script content for testing"
    files = {"file": ("script.txt", io.BytesIO(content), "text/plain")}

    # 1. Upload
    response = await async_client.post("/api/v1/files/upload", files=files)
    assert response.status_code == 201
    data = response.json()
    assert "file_id" in data
    assert data["filename"] == "script.txt"
    assert data["content_type"] == "text/plain"
    assert data["size"] == len(content)

    file_id = data["file_id"]

    # 2. Retrieve
    get_resp = await async_client.get(f"/api/v1/files/{file_id}")
    assert get_resp.status_code == 200
    assert get_resp.content == content
    assert "text/plain" in get_resp.headers.get("content-type", "")
    assert "script.txt" in get_resp.headers.get("content-disposition", "")

    # Clean up
    del_resp = await async_client.delete(f"/api/v1/files/{file_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


@pytest.mark.asyncio
async def test_storage_service_list_and_delete(async_client: httpx.AsyncClient):
    """Test listing files with prefix and deleting files."""
    content1 = b"Poster image data 1"
    content2 = b"Poster image data 2"

    f1 = {"file": ("poster1.jpg", io.BytesIO(content1), "image/jpeg")}
    f2 = {"file": ("poster2.jpg", io.BytesIO(content2), "image/jpeg")}

    res1 = await async_client.post("/api/v1/files/upload", files=f1)
    res2 = await async_client.post("/api/v1/files/upload", files=f2)
    assert res1.status_code == 201
    assert res2.status_code == 201

    id1 = res1.json()["file_id"]
    id2 = res2.json()["file_id"]

    # List all files under prefix "uploads/"
    list_resp = await async_client.get("/api/v1/files?prefix=uploads/")
    assert list_resp.status_code == 200
    file_list = list_resp.json()
    assert isinstance(file_list, list)
    file_ids = [item["file_id"] for item in file_list]
    assert id1 in file_ids
    assert id2 in file_ids

    # Delete first file
    del1 = await async_client.delete(f"/api/v1/files/{id1}")
    assert del1.status_code == 200
    assert del1.json()["deleted"] is True

    # Delete second file
    del2 = await async_client.delete(f"/api/v1/files/{id2}")
    assert del2.status_code == 200
    assert del2.json()["deleted"] is True


@pytest.mark.asyncio
async def test_storage_nonexistent_file_returns_404(async_client: httpx.AsyncClient):
    """Test that requesting or deleting a nonexistent file returns HTTP 404."""
    nonexistent_id = "00000000-0000-0000-0000-000000000000"

    # GET nonexistent
    get_resp = await async_client.get(f"/api/v1/files/{nonexistent_id}")
    assert get_resp.status_code == 404
    err_json = get_resp.json()
    assert err_json["type"] == "FileNotFound"

    # DELETE nonexistent
    del_resp = await async_client.delete(f"/api/v1/files/{nonexistent_id}")
    assert del_resp.status_code == 404
    err_json = del_resp.json()
    assert err_json["type"] == "FileNotFound"


@pytest.mark.asyncio
async def test_storage_service_unit():
    """Direct unit tests for StorageService methods."""
    test_svc = storage_service
    test_content = b"Unit test storage service raw content"

    upload_result = await test_svc.upload_file(
        file_bytes=test_content,
        filename="test_unit.bin",
        content_type="application/octet-stream",
    )
    assert "file_id" in upload_result
    file_id = upload_result["file_id"]

    # Retrieve
    file_info = await test_svc.get_file(file_id)
    assert file_info["filename"] == "test_unit.bin"
    assert file_info["size"] == len(test_content)

    # Clean body stream
    body = file_info.get("body")
    if body:
        body.close()

    # List
    files = await test_svc.list_files(prefix=f"uploads/{file_id}")
    assert len(files) == 1
    assert files[0]["file_id"] == file_id

    # Delete
    del_res = await test_svc.delete_file(file_id)
    assert del_res["deleted"] is True

    # After deletion, get should raise StorageFileNotFoundError
    with pytest.raises(StorageFileNotFoundError):
        await test_svc.get_file(file_id)


@pytest.mark.asyncio
async def test_storage_custom_path_and_url_encoded_keys(async_client: httpx.AsyncClient):
    """Test retrieval and deletion of files with nested folder paths and percent-encoding."""
    custom_key = "movies/action/ZORO.jfif"
    content = b"Image content for Zoro action movie"
    storage_service.s3_client.put_object(
        Bucket=storage_service.bucket_name,
        Key=custom_key,
        Body=content,
        ContentType="image/jpeg",
    )

    # 1. Retrieve via URL-encoded path
    encoded_path = "movies%2Faction%2FZORO.jfif"
    get_resp = await async_client.get(f"/api/v1/files/{encoded_path}")
    assert get_resp.status_code == 200
    assert get_resp.content == content

    # 2. Delete via URL-encoded path
    del_resp = await async_client.delete(f"/api/v1/files/{encoded_path}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True

    # 3. Subsequent GET should return 404
    get_resp_after = await async_client.get(f"/api/v1/files/{encoded_path}")
    assert get_resp_after.status_code == 404


@pytest.mark.asyncio
async def test_storage_generate_presigned_urls_and_s3_transfer(async_client: httpx.AsyncClient):
    """Test generating presigned URLs (PUT and GET) and interacting directly with S3."""
    payload = {
        "filename": "interstellar_poster.jpg",
        "content_type": "image/jpeg",
        "expires_in": 3600,
    }

    # 1. Generate both presigned URLs from backend
    res = await async_client.post("/api/v1/files/presigned-urls", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert "file_id" in data
    assert "upload_url" in data
    assert "download_url" in data
    assert "interstellar_poster.jpg" in data["key"]

    file_id = data["file_id"]
    upload_url = data["upload_url"]
    download_url = data["download_url"]

    # 2. Upload file directly to S3 using upload_url (HTTP PUT)
    test_bytes = b"DIRECT_S3_PRESIGNED_UPLOAD_TEST_BYTES"
    async with httpx.AsyncClient() as s3_client:
        put_resp = await s3_client.put(
            upload_url,
            content=test_bytes,
            headers={"Content-Type": "image/jpeg"},
        )
        assert put_resp.status_code in (200, 204)

        # 3. Download file directly from S3 using download_url (HTTP GET)
        get_resp = await s3_client.get(download_url)
        assert get_resp.status_code == 200
        assert get_resp.content == test_bytes

    # 4. Generate presigned download URL for existing file
    dl_res = await async_client.get(f"/api/v1/files/presigned-download/{file_id}")
    assert dl_res.status_code == 200
    existing_dl_url = dl_res.json()["download_url"]

    async with httpx.AsyncClient() as s3_client:
        existing_get_resp = await s3_client.get(existing_dl_url)
        assert existing_get_resp.status_code == 200
        assert existing_get_resp.content == test_bytes

    # 5. Clean up
    del_resp = await async_client.delete(f"/api/v1/files/{file_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


