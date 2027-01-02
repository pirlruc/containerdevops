"""Every reusable job takes its runner from the caller (CI-018)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from workflow_step import WORKFLOWS

# The pinned commondevops has no runs_on in this workflow.
NO_RUNNER_INPUT = "common-release-digests.yml"
DEFAULT = '"ubuntu-24.04"'


def reusables() -> list[tuple[str, dict[str, Any]]]:
    """Return the workflows that another workflow can call."""
    found = []
    for path in sorted(Path(WORKFLOWS).glob("*.yml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        # YAML reads the key "on" as true.
        if "workflow_call" in (data[True] or {}):
            found.append((path.name, data))
    return found


@pytest.mark.parametrize(("name", "data"), reusables(), ids=[name for name, _ in reusables()])
def test_a_reusable_reads_runs_on(name: str, data: dict[str, Any]) -> None:
    """A caller moves every job to its own runners, also the nested ones."""
    inputs = data[True]["workflow_call"]["inputs"]
    assert inputs["runs_on"]["default"] == DEFAULT, name
    for job, body in data["jobs"].items():
        if "uses" in body:
            if NO_RUNNER_INPUT not in body["uses"]:
                assert "inputs.runs_on" in str(body["with"].get("runs_on")), f"{name}: {job}"
        else:
            assert "fromJSON(inputs.runs_on" in body["runs-on"], f"{name}: {job}"
