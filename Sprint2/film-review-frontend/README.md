# Film Review Frontend Build Gate

The production build runs a pre-deployment gate automatically through npm's
`prebuild` lifecycle:

1. Require `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_API_UI_URL`, and
   `BACKEND_HEALTHCHECK_URL`.
2. Verify the backend health endpoint responds successfully.
3. Run the frontend Jest test suite.
4. Run `next build` only if all previous steps pass.

The backend must already be running when the Docker image is built because
Docker builds the frontend before Compose starts its services. From the
repository root, start the API and wait for its startup gate and health
endpoint to succeed:

```powershell
docker compose up -d api
Invoke-WebRequest http://localhost:8000/health
docker compose build frontend
docker compose up -d frontend
```

The Docker build checks the host-published API through
`host.docker.internal`; the public API URLs embedded in the frontend remain
`http://localhost:8000` for the user's browser.

To run the environment, connectivity, tests, and build gate locally, provide
the three required variables and run `npm run build`.
