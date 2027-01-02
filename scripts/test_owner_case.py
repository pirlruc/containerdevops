"""An owner with capital letters gives lower-case image references (CDO-OWNERCASE-001)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from workflow_step import WORKFLOWS, run_step, step

# An image reference that takes the owner as GitHub writes it.
DIRECT = re.compile(
    r"ghcr\.io/\$\{\{[^}]*github\.repository_owner"
    r"|format\('ghcr\.io/\{0\}[^']*'(?:, [a-z0-9_.-]+)*?, github\.repository_owner"
)


@pytest.mark.parametrize(
    "planted",
    [
        "image: ghcr.io/${{ github.repository_owner }}/app",
        "image: ghcr.io/${{ inputs.owner || github.repository_owner }}/app",
        "image: ${{ format('ghcr.io/{0}/{1}@{2}', github.repository_owner, a, b) }}",
    ],
)
def test_the_lint_finds_a_planted_reference(planted: str) -> None:
    """A registry accepts lower case only, and an expression cannot lower it."""
    assert DIRECT.search(planted)


@pytest.mark.parametrize("path", sorted(WORKFLOWS.glob("*.yml")), ids=lambda path: path.name)
def test_no_reference_takes_the_owner_as_written(path: Path) -> None:
    """The owner is converted once and read from there."""
    assert not DIRECT.search(path.read_text(encoding="utf-8"))


def executable(work: Path, name: str, body: str) -> None:
    """Put a stub program first on PATH."""
    stub = work / "bin" / name
    stub.write_text(f'#!/bin/sh\necho "{name} $*" >> "$LOG"\n{body}\n')
    stub.chmod(0o755)


@pytest.fixture
def checkout(stub_docker: Path) -> Path:
    """The scripts where a job checks them out."""
    folder = stub_docker / "_containerdevops"
    folder.mkdir()
    (folder / "scripts").symlink_to(Path(__file__).resolve().parent)
    return stub_docker


def outputs(work: Path) -> str:
    """Return what the step wrote to its outputs."""
    return (work / "output").read_text()


def test_the_handoff_is_pushed_under_the_lower_case_owner(checkout: Path) -> None:
    """``docker tag`` refuses capitals."""
    executable(checkout, "docker", 'case "$1 $2" in "image inspect") echo "ghcr.io/exampleorg/app@sha256:1" ;; esac')
    env = {"IMAGE_NAME": "app:ci", "ARTIFACT_NAME": "a", "HANDOFF_PACKAGE": "", "OWNER": "ExampleOrg", "RUN_ID": "1"}
    script = step("container-build.yml", "build", "Push ephemeral GHCR handoff")
    code, output = run_step(checkout, script, **env)
    assert code == 0, output
    assert "ExampleOrg" not in (checkout / "log").read_text()
    assert "ghcr.io/exampleorg/app:ci-run-1-a" in (checkout / "log").read_text()


@pytest.mark.parametrize("given", ["", "ExampleOrg"])
def test_the_publish_owner_is_lower_case(stub_docker: Path, given: str) -> None:
    """The input is converted as the repository owner is."""
    env = {"GITHUB_OWNER": given, "OWNER": "ExampleOrg", "IMAGE_NAME": "app", "DOCKERHUB_IMAGE": ""}
    code, output = run_step(stub_docker, step("container-publish.yml", "publish", "Owner"), **env)
    assert code == 0, output
    assert "owner=exampleorg\n" in outputs(stub_docker)
    assert "ghcr.io/exampleorg/app\n" in outputs(stub_docker)


def test_a_retag_reads_a_source_with_capitals(stub_docker: Path) -> None:
    """A direct caller composes the source from ``github.repository_owner``."""
    env = {"SOURCE": "ghcr.io/ExampleOrg/app@sha256:1", "TAGS": "ghcr.io/exampleorg/app:V1"}
    code, output = run_step(stub_docker, step("container-publish.yml", "publish", "Retag"), **env)
    assert code == 0, output
    log = (stub_docker / "log").read_text()
    assert "--tag ghcr.io/exampleorg/app:V1 ghcr.io/exampleorg/app@sha256:1" in log


@pytest.mark.parametrize(
    ("image", "ref"),
    [
        ("ghcr.io/ExampleOrg/app@sha256:1", "ghcr.io/exampleorg/app@sha256:1"),
        ("ghcr.io/ExampleOrg/App:V1.0-RC", "ghcr.io/exampleorg/app:V1.0-RC"),
        ("ghcr.io/ExampleOrg/app:V1@sha256:1", "ghcr.io/exampleorg/app:V1@sha256:1"),
        ("containerdevops-ci:Local", "containerdevops-ci:Local"),
        ("localhost:5000/app", "localhost:5000/app"),
    ],
)
def test_the_scan_reads_a_reference_with_capitals(stub_docker: Path, image: str, ref: str) -> None:
    """Only the name of a GHCR image is converted, and a tag keeps its case."""
    code, output = run_step(stub_docker, step("container-scan.yml", "scan", "Require image ref"), IMAGE=image)
    assert code == 0, output
    assert outputs(stub_docker) == f"image={ref}\n"


def test_the_scan_uses_the_converted_reference() -> None:
    """Every later step reads the output."""
    text = (WORKFLOWS / "container-scan.yml").read_text(encoding="utf-8")
    steps: list[dict[str, Any]] = yaml.safe_load(text)["jobs"]["scan"]["steps"]
    first = next(index for index, item in enumerate(steps) if item.get("id") == "ref")
    later = [item["env"]["IMAGE"] for item in steps[first + 1 :] if "IMAGE" in item.get("env", {})]
    assert later and set(later) == {"${{ steps.ref.outputs.image }}"}


def test_the_cleanup_reads_the_lower_case_package(checkout: Path) -> None:
    """``imagetools inspect`` refuses capitals."""
    executable(checkout, "gh", "printf '1\\tsha256:1\\tci-run-1\\n2\\tsha256:2\\tv1\\n'")
    env = {"OWNER": "ExampleOrg", "PKG": "app", "TAG": "ci-run-1", "REGISTRY": "ghcr.io", "GH_TOKEN": "x", "ACTOR": "a"}
    script = step("container-handoff-cleanup.yml", "cleanup", "Delete")
    code, output = run_step(checkout, script, **env)
    assert code == 0, output
    assert "ghcr.io/exampleorg/app@sha256:2" in (checkout / "log").read_text()


@pytest.mark.parametrize("job", ["list", "delete"])
def test_the_sweep_gets_the_lower_case_owner(stub_docker: Path, job: str) -> None:
    """The API ignores the case, and the references that the sweep reads do not."""
    executable(stub_docker, "python3", "")
    steps = yaml.safe_load((WORKFLOWS / "container-registry-sweep.yml").read_text(encoding="utf-8"))["jobs"][job]
    script = next(item["run"] for item in steps["steps"] if "registry_sweep.py" in item.get("run", ""))
    env = {"OWNER": "ExampleOrg", "PKG": "app", "DAYS": "7", "GH_TOKEN": "x", "ACTOR": "a"}
    code, output = run_step(stub_docker, script, **env)
    assert code == 0, output
    assert "--owner exampleorg " in (stub_docker / "log").read_text()


def test_the_pipeline_converts_the_owner_in_its_first_job(stub_docker: Path) -> None:
    """The settings job holds no secret, so Actions keeps the output."""
    script = step("container-image-pipeline.yml", "settings", "Lower-case the owner")
    code, output = run_step(stub_docker, script, OWNER="ExampleOrg")
    assert code == 0, output
    assert outputs(stub_docker) == "owner=exampleorg\n"
    jobs = yaml.safe_load((WORKFLOWS / "container-image-pipeline.yml").read_text(encoding="utf-8"))["jobs"]
    assert "secrets." not in str(jobs["settings"])
    for name, body in jobs.items():
        if "needs.settings.outputs.owner" in str(body):
            assert "settings" in body["needs"], name
