# Exercise: Extract a TypeScript Utility and Publish It to npm

Continue my existing Day 1 TypeScript npm package publishing exercise. Do not recreate the project or start from scratch.

## Existing project structure

My Film Review Frontend is located at:

`C:\Users\monish\Desktop\python-learning\Sprint2\film-review-frontend`

Inside it, I have created a separate npm package project:

`film-review-frontend/api-response-utils/`

The package currently contains:
- `src/index.ts`
- `package.json`
- `package-lock.json`
- `tsconfig.json`
- `node_modules/`

I have already:
- Initialized the npm package using `npm init -y`.
- Installed `typescript` and `tsup` as development dependencies.
- Created and configured `tsconfig.json`.
- Created `src/index.ts`.
- Started implementing the `parseApiError(error: unknown): string` function.

## Requirements

Complete the exercise using the existing code and project structure.

### 1. Inspect before modifying
- Inspect the existing package files and Film Review Frontend.
- Check the current TypeScript error in `src/index.ts`.
- Check whether the frontend already contains an API error parser.
- Reuse the existing implementation if appropriate; do not introduce duplicate functionality.
- Fix existing issues without unnecessarily changing working code.

### 2. Build the TypeScript package
- Configure `tsup` to generate CommonJS and ESM JavaScript output.
- Generate TypeScript `.d.ts` declaration files.
- Configure `package.json` correctly using `main`, `module`, `exports`, `types`, and `files`.
- Ensure consumers can import the package and receive TypeScript type information.

### 3. Publish to the real npm registry
- Use a scoped package name in the format `@scope/api-response-utils`.
- Use the existing npm account scope if available; ask me if it cannot be determined.
- Configure the package for public npm publishing.
- Apply semantic versioning.
- Publish to the real npm registry only after the package is built and verified. Ask me before performing the actual publication.

### 4. Verify independent installation
- Create a temporary, completely separate test project outside the package directory and frontend project.
- Install the published package using its scoped npm registry name.
- Do not use `file:` dependencies, local paths, or npm links.
- Verify that the package imports correctly and TypeScript declarations resolve.

### 5. Integrate into Film Review Frontend
- Install the published package in the existing Film Review Frontend using its scoped registry name.
- Remove the old inline copy of the extracted utility only after confirming the package works.
- Update existing imports to use the published package.
- Do not modify unrelated frontend functionality.

### 6. Published package contents
The published npm package must contain only:
- `package.json`
- Compiled JavaScript output.
- TypeScript declaration files.

Exclude:
- `.env` files.
- `node_modules`.
- Tests and test output.
- Source maps.
- Unnecessary development files.

## Important restrictions
- Preserve all existing Film Review Frontend functionality.
- Do not delete, recreate, or overwrite existing project configuration unnecessarily.
- Do not introduce additional utilities or features.
- Do not add unnecessary dependencies.
- Do not modify unrelated backend or frontend files.
- Keep the implementation simple and limited to the exercise requirements.
- Explain each important change briefly before making it.
- Work step by step and stop after each major step for my verification.
- Do not proceed to publishing until I explicitly approve it.

**Goal:** Successfully publish a reusable scoped TypeScript package to the real npm registry, verify independent installation, and integrate the published package into Film Review Frontend.