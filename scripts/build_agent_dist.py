"""Build the AgentCore deployment artifact for Linux ARM64."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path


def main() -> None:
    """Export dependencies, assemble the agent, and create the ZIP artifact."""
    parser = argparse.ArgumentParser(
        description="Build the HITL payments AgentCore deployment artifact."
    )
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--artifact-path", type=Path, required=True)
    args = parser.parse_args()

    project_root = args.project_root.resolve()
    build_dir = args.build_dir.resolve()
    artifact_path = args.artifact_path.resolve()

    if build_dir == project_root or not build_dir.is_relative_to(project_root):
        raise ValueError("build_dir must be a child directory of project_root")
    if not artifact_path.is_relative_to(project_root):
        raise ValueError("artifact_path must be inside project_root")

    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True)

    with tempfile.TemporaryDirectory(prefix="hitl-agent-build-") as temp_dir:
        requirements_path = Path(temp_dir) / "requirements.txt"
        subprocess.run(
            [
                "uv",
                "export",
                "--frozen",
                "--no-dev",
                "--no-hashes",
                "--no-emit-project",
                "--output-file",
                str(requirements_path),
            ],
            cwd=project_root,
            check=True,
        )
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--python-platform",
                "aarch64-unknown-linux-gnu",
                "--python-version",
                "3.13",
                "--target",
                str(build_dir),
                "--requirements",
                str(requirements_path),
            ],
            cwd=project_root,
            check=True,
        )

    shutil.copy2(project_root / "main.py", build_dir / "main.py")
    shutil.copytree(
        project_root / "agent",
        build_dir / "agent",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    if artifact_path.exists():
        artifact_path.unlink()
    shutil.make_archive(
        str(artifact_path.with_suffix("")),
        "zip",
        root_dir=build_dir,
    )
    print(f"Created AgentCore artifact: {artifact_path}")


if __name__ == "__main__":
    main()
