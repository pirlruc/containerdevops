"""An advisory build that fails pushes no image, so the run says it and no scan starts (CI-035)."""

from __future__ import annotations

from pathlib import Path

import yaml
from workflow_step import WORKFLOWS, run_step, step

REPORT = "Report a failed advisory build"


def jobs(workflow: str) -> dict[str, dict[str, object]]:
    """Return the jobs of one workflow."""
    return dict(yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))["jobs"])


def test_a_failed_advisory_build_is_an_error_annotation(tmp_path: Path) -> None:
    """The annotation names the image, and the job keeps its advisory result."""
    script = step("container-build.yml", "build", REPORT)
    code, output = run_step(tmp_path, script, IMAGE_NAME="ci-x:ci-debian")
    assert code == 0, output
    assert "::error::the build of ci-x:ci-debian failed, so nothing was scanned" in output.splitlines()


def test_the_report_runs_only_for_a_failed_advisory_build() -> None:
    """A blocking build fails the job itself."""
    steps = jobs("container-build.yml")["build"]["steps"]
    item = next(entry for entry in steps if entry.get("name") == REPORT)  # type: ignore[attr-defined]
    assert item["if"] == "env.ADVISORY == 'true' && steps.build.outcome == 'failure'"


def test_no_scan_starts_without_a_digest() -> None:
    """The reference ghcr.io/<owner>/@ is not valid, and the scan failed on it with no reason."""
    pipeline = jobs("container-image-pipeline.yml")
    scans = {name: job for name, job in pipeline.items() if str(job.get("uses", "")).endswith("container-scan.yml")}
    assert sorted(scans) == ["scan", "scan-alpine", "scan-posture", "scan-posture-alpine"]
    for name, job in scans.items():
        build = "build-alpine" if name.endswith("alpine") else "build"
        assert f"needs.{build}.outputs.digest != ''" in str(job["if"]), name
