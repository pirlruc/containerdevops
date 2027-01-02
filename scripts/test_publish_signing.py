"""The signing steps of container-publish.yml fail the job, and they name their signer."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from workflow_step import WORKFLOWS, run_step, step


def publish_steps() -> list[dict[str, Any]]:
    """Return the steps of the publish job."""
    text = (WORKFLOWS / "container-publish.yml").read_text(encoding="utf-8")
    return list(yaml.safe_load(text)["jobs"]["publish"]["steps"])


@pytest.mark.parametrize(
    "name",
    [
        "Verify multi-arch (DOCKER-TEST-002)",
        "Resolve the digest of the published tags",
        "Cosign sign (keyless)",
        "Attest provenance",
        "Attest provenance of the published tags",
        "Verify provenance",
    ],
)
def test_a_requested_check_fails_the_job(name: str) -> None:
    """``blocking: false`` is for build findings, not for a signature (SC-SIGN-002)."""
    item = next(step for step in publish_steps() if step.get("name") == name)
    assert "continue-on-error" not in item


def workflow_env(name: str) -> str:
    """Return a workflow-level variable of container-publish.yml."""
    text = (WORKFLOWS / "container-publish.yml").read_text(encoding="utf-8")
    return str(yaml.safe_load(text)["env"][name])


PUBLISHER = "containerdevops/.github/workflows/container-publish.yml@refs/tags/1.0.0"


@pytest.mark.parametrize(
    ("identity", "accepted"),
    [
        (f"https://github.com/pirlruc/{PUBLISHER}", True),
        (f"https://github.com/NjordLabs/{PUBLISHER}", True),
        (f"https://github.com/other/{PUBLISHER}", False),
        (f"https://github.com/pirlrucx/{PUBLISHER}", False),
        (f"https://githubXcom/pirlruc/{PUBLISHER}", False),
        ("https://github.com/NjordLabs/containerdevops/.github/workflows/container-scan.yml@x", False),
    ],
)
def test_the_signer_is_the_publish_workflow_of_either_owner(identity: str, accepted: bool) -> None:
    """A signature made after the move passes, and one of another repository does not."""
    assert bool(re.search(workflow_env("SIGNER_IDENTITY"), identity)) is accepted


@pytest.fixture
def publish_workspace(stub_docker: Path) -> Path:
    """The docker stub, a cosign stub, and the scripts where the job checks them out."""
    cosign = stub_docker / "bin" / "cosign"
    cosign.write_text('#!/bin/sh\necho "cosign $*" >> "$LOG"\n')
    cosign.chmod(0o755)
    checkout = stub_docker / "_containerdevops"
    checkout.mkdir()
    (checkout / "scripts").symlink_to(Path(__file__).resolve().parent)
    return stub_docker


@pytest.mark.parametrize("name", ["Cosign sign (keyless)", "Verify provenance"])
def test_the_check_binds_the_repository_of_the_run(publish_workspace: Path, name: str) -> None:
    """The certificate of another repository's run of the same workflow is refused."""
    env = {
        "PACKAGE": "ghcr.io/o/i",
        "IMAGE_DIGEST": "sha256:1",
        "TAG_DIGEST": "sha256:1",
        "SIGNER_IDENTITY": workflow_env("SIGNER_IDENTITY"),
        "GITHUB_REPOSITORY": "ExampleOrg/app",
        "HOME": str(publish_workspace),
    }
    code, output = run_step(publish_workspace, step("container-publish.yml", "publish", name), **env)
    assert code == 0, output
    log = (publish_workspace / "log").read_text()
    check = next(line for line in log.splitlines() if line.startswith("run "))
    assert "--certificate-github-workflow-repository ExampleOrg/app" in check
    assert "(pirlruc|NjordLabs)" in check


def test_a_caller_without_a_repository_is_not_bound(publish_workspace: Path) -> None:
    """The rescans check images of several repositories."""
    script = "sh _containerdevops/scripts/verify-image-signature.sh ghcr.io/o/i:1 '^https://x/' all"
    code, output = run_step(publish_workspace, script, HOME=str(publish_workspace))
    assert code == 0, output
    assert "workflow-repository" not in (publish_workspace / "log").read_text()


def test_the_summary_names_the_signer_workflow_of_the_job(publish_workspace: Path) -> None:
    """``gh attestation verify`` needs the repository of the signing workflow."""
    summary = publish_workspace / "summary"
    env = {
        "JOB": '{\n  "workflow_repository": "NjordLabs/containerdevops",\n  "workflow_sha": "a"\n}',
        "PACKAGE": "ghcr.io/o/i",
        "IMAGE_DIGEST": "sha256:1",
        "GITHUB_REPOSITORY": "ExampleOrg/app",
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    script = step("container-publish.yml", "publish", "Print the attestation check")
    code, output = run_step(publish_workspace, script, **env)
    assert code == 0, output
    assert (
        "gh attestation verify oci://ghcr.io/o/i@sha256:1 --repo ExampleOrg/app "
        "--signer-workflow NjordLabs/containerdevops/.github/workflows/container-publish.yml"
    ) in summary.read_text()


def test_no_attestation_asks_for_a_storage_record() -> None:
    """The record needs ``artifact-metadata: write``, which this job cannot ask of every caller."""
    pushed = [step for step in publish_steps() if step.get("with", {}).get("push-to-registry")]
    assert len(pushed) == 2
    for item in pushed:
        assert item["with"]["create-storage-record"] is False


ATTEST_STEPS = [
    "Attest provenance",
    "Attest provenance of the published tags",
    "Verify provenance",
    "Print the attestation check",
]


@pytest.mark.parametrize("trigger", ["workflow_call", "workflow_dispatch"])
def test_attest_is_on_unless_the_caller_turns_it_off(trigger: str) -> None:
    """A trigger without the input would skip the attestation without a word."""
    text = (WORKFLOWS / "container-publish.yml").read_text(encoding="utf-8")
    assert yaml.safe_load(text)[True][trigger]["inputs"]["attest"]["default"] is True


@pytest.mark.parametrize("item", publish_steps(), ids=lambda item: str(item.get("name", item.get("uses"))))
def test_attest_false_keeps_the_signature(item: dict[str, Any]) -> None:
    """A private repository on the Free plan can sign and cannot attest (SC-SIGN-001)."""
    condition = str(item.get("if", ""))
    assert ("inputs.attest" in condition) is (item.get("name") in ATTEST_STEPS)


def test_the_pipeline_passes_upload_sarif_to_each_scan() -> None:
    """A repository without code scanning turns the upload off (CI-053)."""
    text = (WORKFLOWS / "container-image-pipeline.yml").read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    assert data[True]["workflow_call"]["inputs"]["upload_sarif"]["default"] is True
    scans = [body for body in data["jobs"].values() if str(body.get("uses", "")).endswith("container-scan.yml")]
    assert len(scans) == 4
    assert all(body["with"]["upload_sarif"] == "${{ inputs.upload_sarif }}" for body in scans)


def pipeline() -> dict[Any, Any]:
    """Return the parsed image pipeline."""
    text = (WORKFLOWS / "container-image-pipeline.yml").read_text(encoding="utf-8")
    return dict(yaml.safe_load(text))


def expression(value: str, public: bool, sign_private: bool) -> bool:
    """Evaluate a ``sign`` or ``attest`` expression of the pipeline."""
    text = str(value).removeprefix("${{").removesuffix("}}").strip()
    text = text.replace("needs.settings.outputs.public == 'true'", str(public))
    text = text.replace("inputs.sign_private", str(sign_private)).replace("||", "or")
    assert set(text.split()) <= {"True", "False", "or"}, value
    return "True" in text.split()


@pytest.mark.parametrize("job", ["publish", "publish-alpine"])
@pytest.mark.parametrize(
    ("public", "sign_private", "sign", "attest"),
    [
        (True, False, True, True),
        (True, True, True, True),
        (False, False, False, False),
        (False, True, True, False),
    ],
)
def test_the_pipeline_signs_a_private_image_only_on_request(
    job: str, public: bool, sign_private: bool, sign: bool, attest: bool
) -> None:
    """A private repository signs with ``sign_private`` and never attests (SC-SIGN-001)."""
    inputs = pipeline()["jobs"][job]["with"]
    assert expression(inputs["sign"], public, sign_private) is sign
    assert expression(inputs["attest"], public, sign_private) is attest


def test_sign_private_is_off_and_names_the_public_log() -> None:
    """A keyless signature writes the repository name to Rekor, so the caller has to ask."""
    item = pipeline()[True]["workflow_call"]["inputs"]["sign_private"]
    assert item["type"] == "boolean"
    assert item["default"] is False
    assert "repository name" in item["description"]
    assert "Rekor" in item["description"]
