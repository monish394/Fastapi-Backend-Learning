const {
  REQUIRED_BUILD_ENVIRONMENT,
  checkBackendReachable,
  getMissingEnvironmentNames,
} = require('../scripts/pre-deploymentcheck');

test('reports every missing or empty build environment variable', () => {
  expect(
    getMissingEnvironmentNames({
      NEXT_PUBLIC_API_URL: 'http://localhost:8000',
      NEXT_PUBLIC_API_UI_URL: ' ',
    }),
  ).toEqual(['NEXT_PUBLIC_API_UI_URL', 'BACKEND_HEALTHCHECK_URL']);
  expect(REQUIRED_BUILD_ENVIRONMENT).toHaveLength(3);
});

test('accepts a successful backend health response', async () => {
  let requestedUrl;
  await checkBackendReachable('http://backend.test/health', async (url) => {
    requestedUrl = url.href;
    return { ok: true, status: 200 };
  });

  expect(requestedUrl).toBe('http://backend.test/health');
});

test('reports a backend health endpoint that responds unsuccessfully', async () => {
  await expect(
    checkBackendReachable('http://backend.test/health', async () => ({
      ok: false,
      status: 503,
    })),
  ).rejects.toThrow(
    'Backend API health check at http://backend.test/health returned HTTP 503.',
  );
});

test('identifies an unreachable backend endpoint', async () => {
  await expect(
    checkBackendReachable('http://backend.test/health', async () => {
      throw new Error('connection refused');
    }),
  ).rejects.toThrow(
    'Backend API is unreachable at http://backend.test/health: connection refused',
  );
});

test('rejects invalid backend health-check URLs', async () => {
  await expect(checkBackendReachable('not-a-url')).rejects.toThrow(
    'Backend API health-check URL is invalid',
  );
});
