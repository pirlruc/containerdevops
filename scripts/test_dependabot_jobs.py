"""A Dependabot pull request runs the checks and skips only what needs a secret (CI-024)."""

from __future__ import annotations

from typing import Any

import pytest
import yaml
from workflow_step import WORKFLOWS

BOT = "github.event.pull_request.user.login"
NOT_BOT = f"{BOT} != 'dependabot[bot]'"
ONLY_BOT = f"{BOT} == 'dependabot[bot]'"
FETCH = "Fetch public containerdevops scripts"


def jobs(workflow: str) -> dict[str, Any]:
    """Return the jobs of a workflow."""
    return dict(yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))["jobs"])


def named(job: dict[str, Any], name: str) -> dict[str, Any]:
    """Return the step of a job with this name."""
    return next(item for item in job["steps"] if item.get("name") == name)


@pytest.mark.parametrize(("workflow", "job"), [("container-iac.yml", "iac"), ("container-compose-smoke.yml", "smoke")])
def test_the_check_runs_for_dependabot(workflow: str, job: str) -> None:
    """A skipped job is a green check that looked at nothing (CI-035)."""
    body = jobs(workflow)[job]
    assert "dependabot" not in str(body.get("if", ""))
    assert named(body, "Checkout containerdevops scripts")["if"] == NOT_BOT
    fetch = named(body, FETCH)
    assert fetch["if"] == ONLY_BOT
    assert fetch["run"] == named(jobs("container-lint.yml")["lint"], FETCH)["run"]


def test_dependabot_uploads_no_sarif() -> None:
    """Its token cannot write security events."""
    assert NOT_BOT in jobs("container-iac.yml")["upload-sarif"]["if"]


@pytest.mark.parametrize("name", ["Registry login for private images", "Registry logout"])
def test_dependabot_does_not_log_in_to_a_private_registry(name: str) -> None:
    """The login needs a secret."""
    assert NOT_BOT in named(jobs("container-compose-smoke.yml")["smoke"], name)["if"]
