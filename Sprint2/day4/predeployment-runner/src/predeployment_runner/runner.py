import asyncio
from typing import Any, Callable, Coroutine, List, Tuple

from predeployment_runner.database import check_database
from predeployment_runner.redis import check_redis


class PreDeploymentRunner:
    """Coordinates and executes pre-deployment connectivity health checks."""

    def __init__(self) -> None:
        self._checks: List[Tuple[str, Callable[[], Coroutine[Any, Any, None]]]] = []

    def add_database_check(self, name: str, url: str) -> "PreDeploymentRunner":
        """Register a database connectivity check."""
        self._checks.append((name, lambda: check_database(name, url)))
        return self

    def add_redis_check(self, url: str) -> "PreDeploymentRunner":
        """Register a Redis connectivity check."""
        self._checks.append(("Redis", lambda: check_redis(url)))
        return self

    def add_custom_check(self, name: str, check_fn: Callable[..., Any]) -> "PreDeploymentRunner":
        """Register a custom sync or async pre-deployment check."""
        if asyncio.iscoroutinefunction(check_fn):
            self._checks.append((name, check_fn))
        else:
            async def _sync_runner():
                check_fn()
            self._checks.append((name, _sync_runner))
        return self

    async def run_all(self) -> None:
        """Execute all registered checks sequentially.

        Raises:
            RuntimeError: If any registered check fails.
        """
        for name, check_fn in self._checks:
            await check_fn()

