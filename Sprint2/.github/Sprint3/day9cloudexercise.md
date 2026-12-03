# Exercise: Extract the Pre-Deployment Runner and Publish It to PyPI

Implement this exercise in the existing Film Review Platform repository.

## Objective

Extract the reusable core of the existing pre-deployment runner into a standalone Python package and publish it to the real PyPI registry. The Film Review Platform must consume the published package instead of maintaining a local copy of the extracted logic.

## Requirements

### 1. Create a Standalone Python Package
- Create a separate package using the modern `src/` layout.
- Use `pyproject.toml` for all package metadata and build configuration.
- Do not introduce `setup.py` or `setup.cfg`.
- Extract only the reusable pre-deployment runner functionality from the existing Film Review Platform.
- Preserve the existing runner's behaviour and checks. Do not unnecessarily rewrite or expand its functionality.

### 2. Apply Semantic Versioning
- Define the package version in `pyproject.toml`.
- Use an appropriate initial version based on the package's release history.
- Follow MAJOR.MINOR.PATCH conventions for subsequent releases.

### 3. Add Package Tests and Enforce Them During Build
- Include at least one test covering the core behaviour of the extracted runner.
- Configure the build workflow so package tests execute before distribution artifacts are built.
- A failing test must stop the build and prevent the publishing workflow from proceeding.
- Do not introduce unrelated test frameworks or unnecessary test infrastructure.

### 4. Build and Publish to Real PyPI
- Build the package using `uv build`.
- Verify that both wheel (`.whl`) and source distribution (`.tar.gz`) artifacts are generated.
- Publish the package to the real PyPI registry using `uv publish` and a securely configured PyPI API token.
- Do not commit API tokens or other publishing credentials to the repository.

### 5. Verify Independent Installation
- Create a completely fresh virtual environment outside the package's development environment.
- Install the published package from real PyPI using its package name, not a local file path.
- Run the package's checks against a test project to verify that the published package works independently.

### 6. Integrate the Published Package into Film Review
- Add the published package to the Film Review Platform using `uv add` and its registry package name.
- Ensure `pyproject.toml` references the registry package, not a `file:` dependency or local path.
- Remove the local pre-deployment implementation that the package replaces.
- Update existing imports and integration points to use the installed package.
- Preserve the existing Film Review pre-deployment checks and their behaviour.

## Completion Criteria

The exercise is complete when:
- The standalone package follows the `src/` layout and uses `pyproject.toml`.
- Package tests run as part of the build workflow and block a failing build.
- The package is published to real PyPI.
- A fresh virtual environment can install it by package name and successfully run its checks against a test project.
- Film Review installs the published package from the registry and no longer maintains a duplicate local copy of the extracted runner.

## Scope Restrictions
- Do not add unrelated features.
- Do not rewrite existing pre-deployment checks unnecessarily.
- Do not introduce additional cloud services or application functionality.
- Do not replace the existing Film Review architecture.
- Implement only what is necessary to satisfy this exercise.