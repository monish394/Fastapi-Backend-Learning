const { spawnSync } = require('node:child_process');
const path = require('node:path');

const FRONTEND_ROOT = path.resolve(__dirname, '..');

const REQUIRED_BUILD_ENVIRONMENT = [
  'NEXT_PUBLIC_API_URL',
  'NEXT_PUBLIC_API_UI_URL',
  'BACKEND_HEALTHCHECK_URL',
];

function getMissingEnvironmentNames(environment = process.env) {
  return REQUIRED_BUILD_ENVIRONMENT.filter(
    (name) => !environment[name]?.trim(),
  );
}

async function checkBackendReachable(
  url,
  fetchImplementation = fetch,
) {
  let healthcheckUrl;
  try {
    healthcheckUrl = new URL(url);
  } catch {
    throw new Error(`Backend API health-check URL is invalid: ${url}`);
  }

  if (!['http:', 'https:'].includes(healthcheckUrl.protocol)) {
    throw new Error(`Backend API health-check URL must use HTTP or HTTPS: ${url}`);
  }

  let response;
  try {
    response = await fetchImplementation(healthcheckUrl, {
      signal: AbortSignal.timeout(5000),
    });
  } catch (error) {
    throw new Error(
      `Backend API is unreachable at ${healthcheckUrl.href}: ${error.message}`,
      { cause: error },
    );
  }

  if (!response.ok) {
    throw new Error(
      `Backend API health check at ${healthcheckUrl.href} returned HTTP ${response.status}.`,
    );
  }
}

async function main(environment = process.env) {
  const missingNames = getMissingEnvironmentNames(environment);
  if (missingNames.length > 0) {
    console.error(
      `Frontend build is blocked. Missing required environment variables:\n${missingNames
        .map((name) => `- ${name}`)
        .join('\n')}`,
    );
    return 1;
  }

  try {
    console.log(
      `==> [FRONTEND PRE-DEPLOYMENT] Checking backend API at ${environment.BACKEND_HEALTHCHECK_URL}...`,
    );
    await checkBackendReachable(environment.BACKEND_HEALTHCHECK_URL);
    console.log('==> [FRONTEND PRE-DEPLOYMENT] Backend API is reachable.');
  } catch (error) {
    console.error(`Frontend build is blocked. ${error.message}`);
    return 1;
  }

  console.log('==> [FRONTEND PRE-DEPLOYMENT] Running frontend tests...');
  const jestExecutable = path.join(
    FRONTEND_ROOT,
    'node_modules',
    'jest',
    'bin',
    'jest.js',
  );
  const testResult = spawnSync(process.execPath, [jestExecutable, '--runInBand'], {
    cwd: FRONTEND_ROOT,
    stdio: 'inherit',
  });

  if (testResult.error) {
    console.error(`Frontend tests could not start: ${testResult.error.message}`);
    return 1;
  }
  if (testResult.status !== 0) {
    console.error('Frontend build is blocked. Tests must pass before building.');
    return testResult.status ?? 1;
  }

  console.log('==> [FRONTEND PRE-DEPLOYMENT] Environment, connectivity, and tests passed.');
  return 0;
}

module.exports = {
  REQUIRED_BUILD_ENVIRONMENT,
  checkBackendReachable,
  getMissingEnvironmentNames,
  main,
};

if (require.main === module) {
  main().then((exitCode) => {
    process.exitCode = exitCode;
  }).catch((error) => {
    console.error(`Frontend build is blocked. ${error.message}`);
    process.exitCode = 1;
  });
}
