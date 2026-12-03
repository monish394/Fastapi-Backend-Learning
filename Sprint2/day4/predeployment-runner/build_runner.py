#!/usr/bin/env python3
"""Build and publishing workflow for predeployment-runner.

Enforces that all package tests pass before distribution artifacts (wheel and sdist)
are built. If any test fails, the build halts immediately.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def run_command(cmd: list[str], cwd: Path) -> None:
    print(f"==> Executing: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        print(f"==> [WORKFLOW ERROR] Command failed with exit code {result.returncode}: {' '.join(cmd)}", file=sys.stderr)
        sys.exit(result.returncode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Enforced test, build, and publish workflow.")
    parser.add_argument("--publish", action="store_true", help="Publish built artifacts to PyPI via uv publish")
    parser.add_argument("--token", type=str, default=None, help="PyPI API token (or set UV_PUBLISH_TOKEN)")
    args = parser.parse_args()

    pkg_root = Path(__file__).resolve().parent

    # Step 1: Run package tests (build gate)
    print("\n==========================================")
    print("Step 1: Running package test suite...")
    print("==========================================")
    run_command(["uv", "run", "--extra", "dev", "pytest", "-v"], cwd=pkg_root)

    # Step 2: Build distribution artifacts (.whl and .tar.gz)
    print("\n==========================================")
    print("Step 2: Building distribution artifacts (uv build)...")
    print("==========================================")
    run_command(["uv", "build"], cwd=pkg_root)

    dist_dir = pkg_root / "dist"
    wheels = list(dist_dir.glob("*.whl"))
    sdists = list(dist_dir.glob("*.tar.gz"))

    if not wheels or not sdists:
        print("==> [BUILD ERROR] Expected both .whl and .tar.gz artifacts in dist/", file=sys.stderr)
        sys.exit(1)

    print(f"\nArtifacts verified successfully in {dist_dir}:")
    for artifact in dist_dir.iterdir():
        print(f"  - {artifact.name} ({artifact.stat().st_size} bytes)")

    # Step 3: Publish to PyPI (if requested)
    if args.publish:
        print("\n==========================================")
        print("Step 3: Publishing to PyPI registry...")
        print("==========================================")
        publish_cmd = ["uv", "publish"]
        if args.token:
            publish_cmd.extend(["--token", args.token])
        run_command(publish_cmd, cwd=pkg_root)
        print("\n==> Package published successfully to PyPI!")


if __name__ == "__main__":
    main()

