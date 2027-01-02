"""The callers of this repository leave Docker Hub out without its secrets (REL-PUB-002)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from workflow_step import WORKFLOWS, run_step, step

GATE = "Decide whether Docker Hub is used"
WORKFLOW_NAMES = ["ci-container-image.yml", "hub-description.yml"]


def jobs(workflow: str) -> dict[str, Any]:
    """Return the jobs of a workflow."""
    return dict(yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))["jobs"])


@pytest.mark.parametrize("workflow", WORKFLOW_NAMES)
@pytest.mark.parametrize(
    ("off", "username", "token", "used"),
    [
        ("false", "true", "true", "true"),
        ("true", "true", "true", "false"),
        ("false", "false", "true", "false"),
        ("false", "true", "false", "false"),
    ],
)
def test_the_switch(stub_docker: Path, workflow: str, off: str, username: str, token: str, used: str) -> None:
    """A repository without the secrets, or with the variable false, fails nothing."""
    script = step(workflow, "settings", GATE)
    code, output = run_step(stub_docker, script, TURNED_OFF=off, HAS_USERNAME=username, HAS_TOKEN=token)
    assert code == 0, output
    assert (stub_docker / "output").read_text() == f"dockerhub={used}\n"


def test_the_image_is_pushed_to_docker_hub_only_when_the_switch_says_so() -> None:
    """An empty name makes the pipeline skip the Hub login, push and description."""
    pipeline = jobs("ci-container-image.yml")["pipeline"]
    assert "settings" in pipeline["needs"]
    assert pipeline["with"]["dockerhub_image"] == (
        "${{ needs.settings.outputs.dockerhub == 'true' && 'pirlruc/ci-container' || '' }}"
    )


def test_the_overview_job_waits_for_the_switch() -> None:
    """The description job logs in to Docker Hub."""
    job = jobs("hub-description.yml")["ci-container"]
    assert (job["needs"], job["if"]) == ("settings", "needs.settings.outputs.dockerhub == 'true'")
