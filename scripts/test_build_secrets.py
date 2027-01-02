"""The reusables that build an image pass build_secrets as a secret (DOCKER-BUILD-005)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml
from workflow_step import WORKFLOWS

SCRIPT = Path(__file__).resolve().parent / "compose-smoke.sh"
VALUE = "not-a-real=value"


def workflow(name: str) -> dict[str, object]:
    """Return a parsed workflow."""
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8")))


@pytest.mark.parametrize("name", ["container-publish.yml", "container-compose-smoke.yml"])
def test_the_secret_is_optional(name: str) -> None:
    """A caller without it sees no change."""
    triggers = workflow(name)[True]  # type: ignore[index]  # YAML reads "on" as true
    assert triggers["workflow_call"]["secrets"]["build_secrets"]["required"] is False


def test_publish_gives_the_secret_to_buildkit_and_not_to_the_arguments() -> None:
    """A build argument stays in the image history."""
    steps = workflow("container-publish.yml")["jobs"]["publish"]["steps"]  # type: ignore[index]
    build = next(step for step in steps if step.get("id") == "rebuild")
    assert build["with"]["secrets"] == "${{ secrets.build_secrets }}"
    assert "build_secrets" not in str(build["with"]["build-args"])


def test_the_smoke_step_passes_the_secret_to_the_script() -> None:
    """Only the step that builds holds it."""
    steps = workflow("container-compose-smoke.yml")["jobs"]["smoke"]["steps"]  # type: ignore[index]
    with_secret = [step["name"] for step in steps if "build_secrets" in str(step)]
    assert with_secret == ["Compose smoke"]


def smoke(work: Path, **env: str) -> tuple[int, str, str]:
    """Run the script and return the code, its output, and what docker saw."""
    stub = work / "bin" / "docker"
    stub.parent.mkdir(exist_ok=True)
    stub.write_text(
        '#!/bin/sh\necho "$* token=${MY_TOKEN:-} all=${BUILD_SECRETS:-}" >> "$LOG"\n'
        'case "$*" in *"config --format json"*) echo \'{"services":{}}\' ;; esac\n'
    )
    stub.chmod(0o755)
    (work / "compose.yml").write_text("services: {}\n")
    log = work / "log"
    log.write_text("")
    base = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(log), "COMPOSE_FILES": "compose.yml"}
    result = subprocess.run(
        ["bash", str(SCRIPT)], cwd=work, env={**base, **env}, capture_output=True, text=True, check=False
    )
    return result.returncode, result.stdout + result.stderr, log.read_text()


def test_a_secret_reaches_compose_as_a_variable(tmp_path: Path) -> None:
    """A compose file reads it with ``secrets: {x: {environment: MY_TOKEN}}``."""
    _, output, log = smoke(tmp_path, BUILD_SECRETS=f"MY_TOKEN={VALUE}\n\n", GITHUB_ACTIONS="true")
    up = next(line for line in log.splitlines() if "up --wait" in line)
    assert f"token={VALUE} all=" in up
    assert up.endswith("all=")
    # The mask covers the value and not only the whole line.
    assert output.count(VALUE) == 1
    assert f"::add-mask::{VALUE}\n" in output


def test_a_local_run_prints_no_value(tmp_path: Path) -> None:
    """The mask command is read by Actions only."""
    _, output, _ = smoke(tmp_path, BUILD_SECRETS=f"MY_TOKEN={VALUE}")
    assert VALUE not in output


@pytest.mark.parametrize("line", ["just-a-value-without-id", "my-token=hidden", "1X=hidden"])
def test_a_bad_line_is_refused_without_its_value(tmp_path: Path, line: str) -> None:
    """The message must not print a secret."""
    code, output, log = smoke(tmp_path, BUILD_SECRETS=line)
    assert (code, "up --wait" in log) == (2, False)
    assert "hidden" not in output
    assert "just-a-value" not in output
