import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def check_database(name: str, url: str) -> None:
    """Validate database connectivity by executing SELECT 1.

    Args:
        name: A descriptive display name for the database (e.g. 'Application database').
        url: The SQLAlchemy connection URL.

    Raises:
        RuntimeError: If database connection or query execution fails.
    """
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        print(f"==> [PRE-DEPLOYMENT] {name} connectivity check passed.")
    except Exception as exc:
        raise RuntimeError(f"{name} connectivity check failed: {exc}") from exc
    finally:
        await engine.dispose()

