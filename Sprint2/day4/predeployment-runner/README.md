# Pre-Deployment Runner

A lightweight pre-deployment connectivity check runner for databases and Redis.

## Features

- **Database Connectivity**: Asynchronously verify database connectivity using SQLAlchemy (`check_database`).
- **Redis Connectivity**: Asynchronously verify Redis connectivity using `redis-py` (`check_redis`).
- **PreDeploymentRunner**: Flexible runner to register and orchestrate sequential pre-flight checks.

## Installation

```bash
pip install predeployment-runner
```
or with `uv`:
```bash
uv add predeployment-runner
```

## Quick Start

```python
import asyncio
from predeployment_runner import PreDeploymentRunner, check_database, check_redis

async def main():
    runner = PreDeploymentRunner()
    runner.add_database_check("Application Database", "postgresql+asyncpg://user:pass@localhost:5432/db")
    runner.add_redis_check("redis://localhost:6379/0")
    await runner.run_all()

if __name__ == "__main__":
    asyncio.run(main())
```

