"""Test helper: read the script of one workflow step and run it with bash."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def step(workflow: str, job: str, name: str) -> str:
    """Return the script of the step whose name starts with ``name``."""
    steps = yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))["jobs"][job]["steps"]
    return str(next(item["run"] for item in steps if item.get("name", "").startswith(name)))


def run_step(work: Path, script: str, **env: str) -> tuple[int, str]:
    """Run a step and return the exit code and its output."""
    (work / "output").write_text("")
    base = {
        "PATH": f"{work / 'bin'}:{os.environ['PATH']}",
        "LOG": str(work / "log"),
        "GITHUB_OUTPUT": str(work / "output"),
        "GITHUB_WORKSPACE": str(work),
    }
    result = subprocess.run(
        ["bash", "-e", "-c", script], cwd=work, env={**base, **env}, capture_output=True, text=True, check=False
    )
    return result.returncode, result.stdout + result.stderr
