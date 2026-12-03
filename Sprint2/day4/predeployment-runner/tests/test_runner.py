import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import redis.asyncio as aioredis
from predeployment_runner import PreDeploymentRunner, check_database, check_redis


@pytest.mark.asyncio
async def test_check_database_success(capsys):
    await check_database("In-memory SQLite", "sqlite+aiosqlite:///:memory:")
    captured = capsys.readouterr()
    assert "==> [PRE-DEPLOYMENT] In-memory SQLite connectivity check passed." in captured.out


@pytest.mark.asyncio
async def test_check_database_failure():
    with patch("predeployment_runner.database.create_async_engine") as mock_engine_factory:
        mock_engine = MagicMock()
        mock_engine.dispose = AsyncMock()
        mock_conn_ctx = MagicMock()
        mock_conn_ctx.__aenter__ = AsyncMock(side_effect=ConnectionRefusedError("Database unreachable"))
        mock_conn_ctx.__aexit__ = AsyncMock(return_value=None)
        mock_engine.connect.return_value = mock_conn_ctx
        mock_engine_factory.return_value = mock_engine

        with pytest.raises(RuntimeError) as exc_info:
            await check_database("Broken DB", "postgresql+asyncpg://invalid:5432/db")

        assert "Broken DB connectivity check failed: Database unreachable" in str(exc_info.value)
        mock_engine.dispose.assert_awaited_once()


@pytest.mark.asyncio
async def test_check_redis_success(capsys):
    mock_client = AsyncMock()
    mock_client.ping = AsyncMock(return_value=True)
    mock_client.aclose = AsyncMock()

    with patch("redis.asyncio.from_url", return_value=mock_client):
        await check_redis("redis://localhost:6379/0")

    mock_client.ping.assert_awaited_once()
    mock_client.aclose.assert_awaited_once()
    captured = capsys.readouterr()
    assert "==> [PRE-DEPLOYMENT] Redis connectivity check passed." in captured.out


@pytest.mark.asyncio
async def test_check_redis_failure():
    mock_client = AsyncMock()
    mock_client.ping = AsyncMock(side_effect=aioredis.ConnectionError("Connection refused"))
    mock_client.aclose = AsyncMock()

    with patch("redis.asyncio.from_url", return_value=mock_client):
        with pytest.raises(RuntimeError) as exc_info:
            await check_redis("redis://localhost:6379/0")

    assert "Redis connectivity check failed: Connection refused" in str(exc_info.value)
    mock_client.aclose.assert_awaited_once()


@pytest.mark.asyncio
async def test_pre_deployment_runner_success(capsys):
    runner = PreDeploymentRunner()
    runner.add_database_check("Test DB", "sqlite+aiosqlite:///:memory:")

    custom_sync_called = False
    def custom_sync_check():
        nonlocal custom_sync_called
        custom_sync_called = True

    custom_async_called = False
    async def custom_async_check():
        nonlocal custom_async_called
        custom_async_called = True

    runner.add_custom_check("Custom Sync", custom_sync_check)
    runner.add_custom_check("Custom Async", custom_async_check)

    await runner.run_all()

    assert custom_sync_called is True
    assert custom_async_called is True
    captured = capsys.readouterr()
    assert "==> [PRE-DEPLOYMENT] Test DB connectivity check passed." in captured.out


@pytest.mark.asyncio
async def test_pre_deployment_runner_failure():
    runner = PreDeploymentRunner()

    def failing_check():
        raise ValueError("Configuration missing")

    runner.add_custom_check("Failing Check", failing_check)

    with pytest.raises(ValueError, match="Configuration missing"):
        await runner.run_all()
