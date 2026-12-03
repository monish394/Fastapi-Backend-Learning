import redis.asyncio as redis


async def check_redis(url: str) -> None:
    """Validate Redis connectivity by issuing a PING.

    Args:
        url: The Redis connection URL (e.g. 'redis://localhost:6379/0').

    Raises:
        RuntimeError: If Redis connection or ping fails.
    """
    client = redis.from_url(url)
    try:
        await client.ping()
        print("==> [PRE-DEPLOYMENT] Redis connectivity check passed.")
    except Exception as exc:
        raise RuntimeError(f"Redis connectivity check failed: {exc}") from exc
    finally:
        await client.aclose()

