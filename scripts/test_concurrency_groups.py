"""Calls of two reusable workflows in one run must not cancel each other (CI-058)."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def called_group(path: Path) -> str:
    """Return the group of a called workflow, with every input as one placeholder."""
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    if "workflow_call" not in workflow[True]:
        return ""
    group = str(workflow["concurrency"]["group"])
    found = re.search(r"\|\| format\('([^']*)'|^\$\{\{ format\('([^']*)'", group)
    text = next(filter(None, found.groups())) if found else group
    return re.sub(r"\{\d\}|\$\{\{[^}]*\}\}", "*", text).rstrip("-*")


def test_each_reusable_workflow_has_its_own_group() -> None:
    """github.workflow is the caller, so equal inputs give equal groups."""
    groups: dict[str, list[str]] = {}
    for path in sorted(WORKFLOWS.glob("*.yml")):
        if group := called_group(path):
            groups.setdefault(group, []).append(path.stem)
    assert len(groups) > 5
    assert {group: names for group, names in groups.items() if len(names) > 1} == {}
