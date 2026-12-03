import asyncio
import os
import sys

from sqlalchemy.engine import make_url
from predeployment_runner import check_database, check_redis


def check_secrets() -> None:
    try:
        from app.config import settings
        from app.config.app_secrets import get_secrets

        get_secrets(settings)
        print("==> [PRE-DEPLOYMENT] Secrets Manager secret reachability check passed.")
        print("    - Database credentials (POSTGRES_USER, POSTGRES_PASSWORD): [OK]")
        print("    - JWT signing secret (TOKEN_SECRET_KEY): [OK]")
    except Exception as exc:
        raise RuntimeError(f"Secrets Manager reachability check failed: {exc}") from exc


async def main() -> None:
    check_secrets()

    from app.config import settings

    database_url = settings.database_url
    await check_database("Application database", database_url)

    if os.getenv("SKIP_STARTUP_TESTS", "0") != "1":
        test_database_url = settings.test_database_url or make_url(
            database_url
        ).set(database="film_review_test").render_as_string(hide_password=False)
        test_database_name = make_url(test_database_url).database
        if test_database_name != "film_review_test":
            raise RuntimeError(
                "TEST_DATABASE_URL must target the dedicated 'film_review_test' database."
            )
        if make_url(database_url).database == test_database_name:
            raise RuntimeError("DATABASE_URL must not point to the test database.")

        await check_database("Test database", test_database_url)

    await check_redis(settings.redis_url)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(f"==> [PRE-DEPLOYMENT ERROR] {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
