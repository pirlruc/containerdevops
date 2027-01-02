"""The signing steps of container-publish.yml fail the job, and they name their signer."""

from __future__ import annotations

from typing import Any

import pytest
import yaml
from workflow_step import WORKFLOWS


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
