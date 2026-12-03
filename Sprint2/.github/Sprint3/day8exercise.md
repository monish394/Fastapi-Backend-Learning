Docker + Docker Compose — Full Stack
Exercise: Film Review Platform — Full-Stack Docker Compose
Objective
Containerise the completed FastAPI API alongside the companion Next.js application from Day 2. Configure the full stack to start with a single command and verify end-to-end functionality across all containers.
Requirements
1. Multi-stage Dockerfile: Create separate build and runtime stages for FastAPI. Include only the dependencies and files required to run the application in the final image.

2. Build context exclusions: Configure .dockerignore files to exclude virtual environments, compiled artefacts, .env files, caches, and test output.

3. Monorepo structure: Organise the Next.js frontend and FastAPI backend as separate workspaces with independent dependencies and Dockerfiles. Keep docker-compose.yml at the repository root.

4. Four-service Compose stack: Configure the frontend, FastAPI API, PostgreSQL, and Redis as separate services connected through a shared Compose network. Use service names rather than localhost for internal database and Redis connections.

5. Health checks and dependencies: Configure PostgreSQL and Redis health checks, and prevent the API from starting until both services report healthy.

6. Automatic migrations and seeding: Run Alembic migrations and the seed script before starting FastAPI. If either command fails, stop startup and exit with a non-zero status.

7. End-to-end verification: Start all four services using docker compose up --build. Verify that the Next.js application loads, film search works through the embedded HTMX view, and review submission persists data to PostgreSQL. Confirm that the background recalculation completes successfully.
Deliverables
- FastAPI multi-stage Dockerfile and .dockerignore
- Next.js Dockerfile and .dockerignore, as appropriate
- Root docker-compose.yml
- Startup entrypoint for migrations, seeding, and API startup
- Verified end-to-end functionality across all four services