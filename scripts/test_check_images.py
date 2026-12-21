"""check-images.sh runs every image and fails when one fails."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent

SCAN = """#!/usr/bin/env bash
echo "$1 $SEV $IMAGE" >> "$LOG"
[[ "$1" != trivy || "$IMAGE" == *gone* ]] || {
    mkdir -p "$RESULTS_DIR"
    printf '{"version":"2.1.0","runs":[{"tool":{"driver":{"name":"T","rules":[{"id":"R"},{"id":"%s"}]}},
      "results":[{"ruleId":"R","ruleIndex":0}]}]}' "$IMAGE" > "$RESULTS_DIR/trivy.sarif"
}
[[ "$IMAGE $1" != *"${BAD:-none}"* ]]
"""
VERIFY = """#!/bin/sh
echo "$1 $2 $3 ${REGISTRY_TOKEN:-no-token}" >> "$LOG"
case "$1" in *bad*) exit 1 ;; esac
"""


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """The script beside stubs of the two scripts that it calls."""
    shutil.copy(HERE / "check-images.sh", tmp_path)
    (tmp_path / "scan-image.sh").write_text(SCAN)
    (tmp_path / "verify-image-signature.sh").write_text(VERIFY)
    (tmp_path / "log").write_text("")
    return tmp_path


def run(work: Path, mode: str, images: str, **env: str) -> tuple[int, str, list[str]]:
    """Return the exit code, the output, and the calls of the stubs."""
    done = subprocess.run(
        ["bash", str(work / "check-images.sh"), mode],
        cwd=work,
        env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LOG": str(work / "log"), **env},
        input=images,
        capture_output=True,
        text=True,
        check=False,
    )
    return (
        done.returncode,
        done.stdout + done.stderr,
        (work / "log").read_text().splitlines(),
    )


def test_the_results_of_all_images_are_one_run(work: Path) -> None:
    """Code scanning accepts one run for a category."""
    code, output, calls = run(work, "scan", "a/x:1@d\n\nb/x:1@d\n", SEV="high")
    assert code == 0, output
    assert calls[:3] == [
        "trivy HIGH a/x:1@d",
        "syft high a/x:1@d",
        "grype high a/x:1@d",
    ]
    sarif = json.loads((work / "scan-results/trivy.sarif").read_text())
    assert len(sarif["runs"]) == 1
    assert sarif["runs"][0]["results"] == [{"ruleId": "R"}, {"ruleId": "R"}]
    assert [rule["id"] for rule in sarif["runs"][0]["tool"]["driver"]["rules"]] == [
        "R",
        "a/x:1@d",
        "b/x:1@d",
    ]


@pytest.mark.parametrize("tool", ["trivy", "syft", "grype"])
def test_a_failed_scan_fails_after_the_last_image(work: Path, tool: str) -> None:
    """The finding of one image does not hide the next image."""
    code, output, calls = run(work, "scan", "a/x@d\nb/x@d\n", SEV="high", BAD=f"a/x@d {tool}")
    assert code == 1
    assert f"scan failed: a/x@d ({tool})" in output
    assert "trivy HIGH b/x@d" in calls


def test_a_scan_without_a_result_leaves_no_empty_file(work: Path) -> None:
    """An empty SARIF file would break the upload."""
    code, _, _ = run(work, "scan", "gone@d\n", SEV="high", BAD="gone@d trivy")
    assert code == 1
    assert not (work / "scan-results/trivy.sarif").exists()


def test_only_the_named_owners_are_verified(work: Path) -> None:
    """A prefix ends at a slash, and the token goes to GHCR only."""
    images = "ghcr.io/me/a@d\nghcr.io/me-too/b@d\ndocker.io/me/c@d\n"
    code, output, calls = run(
        work,
        "verify",
        images,
        VERIFY_PREFIXES="ghcr.io/me docker.io/me/",
        IDENTITY="id",
        GHCR_TOKEN="t",
    )
    assert code == 0, output
    assert calls == ["ghcr.io/me/a@d id all t", "docker.io/me/c@d id all no-token"]


@pytest.mark.parametrize(
    ("images", "allow", "code"),
    [("ghcr.io/me/bad@d\n", "", 1), ("x/a@d\n", "", 1), ("x/a@d\n", "true", 0)],
)
def test_a_bad_signature_or_no_match_fails(work: Path, images: str, allow: str, code: int) -> None:
    """No image below the prefix is an error, unless the caller accepts it."""
    env = {
        "VERIFY_PREFIXES": "ghcr.io/me",
        "IDENTITY": "id",
        "VERIFY_MODE": "signature",
        "ALLOW_NO_MATCH": allow,
    }
    assert run(work, "verify", images, **env)[0] == code


def test_an_empty_list_and_a_wrong_mode_fail(work: Path) -> None:
    """Nothing to check is an error (CI-035)."""
    assert run(work, "scan", "\n", SEV="high")[0] == 1
    assert run(work, "other", "a@d\n")[0] == 2
