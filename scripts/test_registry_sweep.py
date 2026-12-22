"""Old handoff versions are listed, and deleted only on request (CDO-SWEEP-001).

A version is a candidate only when every tag starts with ci-run- and it is old.
A candidate that a tagged index references stays, because that index is a
published image. Nothing is deleted when the list or any index cannot be read,
and without --delete nothing is deleted at all.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import registry_sweep as rs
import yaml

NOW = datetime(2026, 12, 22, tzinfo=UTC)
OLD = "2026-11-01T00:00:00Z"
NEW = "2026-12-21T00:00:00Z"


def version(vid: int, digest: str, tags: list[str], updated: str = OLD) -> dict[str, Any]:
    """One version as the API lists it."""
    return {"id": vid, "name": digest, "updated_at": updated, "metadata": {"container": {"tags": tags}}}


class Registry:
    """A fake gh and docker that answer from a version list and a set of indexes."""

    def __init__(self, versions: list[dict[str, Any]], indexes: dict[str, list[str]], broken: str = "") -> None:
        """Keep the answers. ``broken`` names the command word that fails."""
        self.versions = versions
        self.indexes = indexes
        self.broken = broken
        self.deleted: list[str] = []
        self.read: list[str] = []

    def __call__(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        """Answer one command."""
        if self.broken and self.broken in command:
            return subprocess.CompletedProcess(command, 1, "", "HTTP 500")
        if "DELETE" in command:
            self.deleted.append(command[-1].rsplit("/", 1)[1])
            return subprocess.CompletedProcess(command, 0, "", "")
        if "imagetools" in command:
            digest = command[-1].split("@", 1)[1]
            self.read.append(digest)
            body = {"manifests": [{"digest": d} for d in self.indexes.get(digest, [])]}
            return subprocess.CompletedProcess(command, 0, json.dumps(body), "")
        return subprocess.CompletedProcess(command, 0, json.dumps([self.versions]), "")


def fleet() -> Registry:
    """A published index over one handoff, an orphan handoff, a new handoff and the rest."""
    return Registry(
        [
            version(1, "sha:pub", ["1.0.0", "latest"]),
            version(2, "sha:kept", ["ci-run-1-app"]),
            version(3, "sha:orphan", ["ci-run-2-app"]),
            version(4, "sha:fresh", ["ci-run-3-app"], updated=NEW),
            version(5, "sha:child", []),
            version(6, "sha:sig", ["sha256-pub.sig"]),
        ],
        {"sha:pub": ["sha:kept", "sha:child"]},
    )


def test_list_mode_names_the_orphan_and_deletes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    """The default lists. The referenced, new, untagged and signature versions are not candidates."""
    registry = fleet()
    assert rs.main(["--owner", "o", "--package", "app"], run=registry, now=NOW) == 0
    out = capsys.readouterr().out
    assert "would delete version 3 (ci-run-2-app" in out
    assert "version 2 (ci-run-1-app) stays" in out
    assert "1 of 6 versions" in out
    assert registry.deleted == []
    assert registry.read == ["sha:pub"]


def test_delete_mode_deletes_only_the_orphan() -> None:
    """--delete removes the candidate and nothing else."""
    registry = fleet()
    assert rs.main(["--owner", "o", "--package", "app", "--delete"], run=registry, now=NOW) == 0
    assert registry.deleted == ["3"]


@pytest.mark.parametrize("broken", ["--paginate", "imagetools"])
def test_a_read_error_stops_before_any_deletion(broken: str, capsys: pytest.CaptureFixture[str]) -> None:
    """The version list and every index are read before the first deletion."""
    registry = fleet()
    registry.broken = broken
    assert rs.main(["--owner", "o", "--package", "app", "--delete"], run=registry, now=NOW) == 1
    assert registry.deleted == []
    assert "Nothing was deleted" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("answer", "message"),
    [("[[]]", "lists no version"), ('[[{"id": 1}]]', "unexpected form"), ("not json", "unexpected form")],
)
def test_an_empty_or_odd_list_fails(answer: str, message: str, capsys: pytest.CaptureFixture[str]) -> None:
    """Nothing listed is not a clean registry (CI-035)."""

    def run(command: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 0, answer, "")

    assert rs.main(["--owner", "o", "--package", "app"], run=run, now=NOW) == 1
    assert message in capsys.readouterr().out


def test_an_index_that_is_not_json_fails(capsys: pytest.CaptureFixture[str]) -> None:
    """A manifest that cannot be parsed cannot prove that a handoff is free."""
    registry = fleet()

    def run(command: list[str]) -> subprocess.CompletedProcess[str]:
        if "imagetools" in command:
            return subprocess.CompletedProcess(command, 0, "<html>", "")
        return registry(command)

    assert rs.main(["--owner", "o", "--package", "app", "--delete"], run=run, now=NOW) == 1
    assert "is not a manifest" in capsys.readouterr().out
    assert registry.deleted == []


def test_a_failed_deletion_is_an_error(capsys: pytest.CaptureFixture[str]) -> None:
    """The run fails and names the version."""
    registry = fleet()
    registry.broken = "DELETE"
    assert rs.main(["--owner", "o", "--package", "app", "--delete"], run=registry, now=NOW) == 1
    assert "version 3 could not be deleted" in capsys.readouterr().out


def test_the_window_and_the_names_are_checked(capsys: pytest.CaptureFixture[str]) -> None:
    """A zero window stops before any call. A package name is quoted in the API path."""
    assert rs.main(["--owner", "o", "--package", "app", "--days", "0"], run=fleet(), now=NOW) == 1
    assert "--days must be 1 or more" in capsys.readouterr().out
    package = rs.Package("o", "a/b", "localhost:5000")
    assert package.api() == "/users/o/packages/container/a%2Fb/versions"
    assert package.ref("sha256:x") == "localhost:5000/o/a/b@sha256:x"


def test_the_default_runner_captures_text() -> None:
    """The real runner returns the output as text."""
    assert rs._run(["printf", "x"]).stdout == "x"


def _sweep_jobs() -> dict[str, Any]:
    """Return the jobs of the reusable sweep workflow."""
    path = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "container-registry-sweep.yml"
    return dict(yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"])


def test_the_list_job_cannot_delete() -> None:
    """A list run holds a read token and never passes --delete (CDO-SWEEPRO-001)."""
    job = _sweep_jobs()["list"]
    assert job["if"] == "${{ !inputs.delete }}"
    assert job["permissions"] == {"packages": "read"}
    assert "--delete" not in json.dumps(job["steps"])


def test_only_the_delete_job_holds_write() -> None:
    """The write scope is on the job that runs only with delete: true."""
    jobs = _sweep_jobs()
    assert sorted(jobs) == ["delete", "list"]
    assert jobs["delete"]["if"] == "${{ inputs.delete }}"
    assert jobs["delete"]["permissions"] == {"packages": "write"}
    assert "--delete" in json.dumps(jobs["delete"]["steps"])
