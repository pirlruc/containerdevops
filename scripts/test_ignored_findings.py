"""The rescan says when an ignored vulnerability has a fixed package (CDO-IGNOREFIX-001)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml
from workflow_step import WORKFLOWS

SCRIPT = Path(__file__).resolve().parent / "scan-image.sh"
IGNORES = """vulnerabilities:
  - id: CVE-1 # deviation: DOCKER-SEC-001
    paths:
      - "**/tool"
    expired_at: 2027-01-16
  - paths: ["**/other"]
    id: "CVE-2"
misconfigurations:
  - id: AVD-DS-0002
"""


def finding(vulnerability: str, fixed: str) -> dict[str, str]:
    """Return one Trivy finding."""
    return {"VulnerabilityID": vulnerability, "PkgName": "lib", "InstalledVersion": "1.0", "FixedVersion": fixed}


def report(work: Path, findings: list[dict[str, str]], ignores: str = IGNORES, **env: str) -> tuple[int, str, str]:
    """Run the comparison with a Trivy stub and return the code, the output, and the calls."""
    (work / "found.json").write_text(json.dumps({"Results": [{"Vulnerabilities": findings}, {}]}))
    (work / ".trivyignore.yaml").write_text(ignores)
    (work / "bin").mkdir(exist_ok=True)
    trivy = work / "bin" / "trivy"
    trivy.write_text(
        '#!/bin/sh\necho "$*" >> "$LOG"\n'
        'while [ $# -gt 0 ]; do case "$1" in --output) cp found.json "$2" ;;\n'
        '--ignorefile) echo "ignore bytes=$(wc -c < "$2")" >> "$LOG" ;; esac; shift; done\n'
    )
    trivy.chmod(0o755)
    log = work / "log"
    log.write_text("")
    base = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(log), "IMAGE": "a:1"}
    result = subprocess.run(
        ["bash", str(SCRIPT), "ignored"], cwd=work, env={**base, **env}, capture_output=True, text=True, check=False
    )
    return result.returncode, result.stdout + result.stderr, log.read_text()


def test_an_ignored_vulnerability_with_a_fix_is_reported(tmp_path: Path) -> None:
    """The ignore goes away at once and not at its end date."""
    code, output, log = report(tmp_path, [finding("CVE-1", "1.1"), finding("CVE-2", "")])
    assert code == 0, output
    assert "::warning::CVE-1 is ignored, and lib 1.0 has a fix in 1.1" in output
    assert "CVE-2 is ignored and has no fixed package" in output
    assert "::warning::CVE-2" not in output
    assert "ignore bytes=0" in log


def test_the_caller_can_make_a_fix_fail_the_run(tmp_path: Path) -> None:
    """A warning on a schedule is easy to miss."""
    assert report(tmp_path, [finding("CVE-1", "1.1")], FAIL_ON_FIXED="true")[0] == 1


def test_an_ignored_vulnerability_without_a_fix_stays_quiet(tmp_path: Path) -> None:
    """No fix is the reason of the ignore."""
    code, output, _ = report(tmp_path, [finding("CVE-1", ""), finding("CVE-2", "")], FAIL_ON_FIXED="true")
    assert code == 0, output
    assert "::warning::" not in output


def test_an_ignore_that_the_image_no_longer_needs_is_listed(tmp_path: Path) -> None:
    """The package left, so the entry can go."""
    code, output, _ = report(tmp_path, [finding("CVE-1", "")], FAIL_ON_FIXED="true")
    assert code == 0
    assert "::warning::CVE-2 is ignored, and the image no longer has it" in output
    assert "AVD-DS-0002" not in output


def test_a_plain_ignore_file_is_read(tmp_path: Path) -> None:
    """``.trivyignore`` has one id on each line."""
    (tmp_path / "plain").write_text("# why\nCVE-1 exp:2027-01-16\nDS002\n")
    code, output, _ = report(tmp_path, [finding("CVE-1", "1.1")], IGNOREFILE="plain")
    assert code == 0, output
    assert "CVE-1 is ignored" in output
    assert "DS002" not in output


def test_entries_that_cannot_be_read_fail(tmp_path: Path) -> None:
    """A list that reads as empty would say that nothing is ignored (CI-035)."""
    code, output, _ = report(tmp_path, [], ignores="vulnerabilities:\n  - {id: CVE-1}\n")
    assert code == 1
    assert "cannot read" in output


def test_without_ignores_nothing_is_scanned_twice(tmp_path: Path) -> None:
    """``none`` means that the scan already shows everything."""
    code, _, log = report(tmp_path, [], IGNOREFILE="none")
    assert (code, log) == (0, "")


def test_the_published_rescan_asks_for_the_report() -> None:
    """The weekly rescan is where a fix is seen first."""
    text = (WORKFLOWS / "container-published-rescan.yml").read_text(encoding="utf-8")
    scan = yaml.safe_load(text)["jobs"]["scan"]["with"]
    assert scan["report_ignores"] is True
    assert scan["fail_on_fixed_ignore"] == "${{ inputs.fail_on_fixed_ignore }}"


@pytest.mark.parametrize("trigger", ["workflow_call", "workflow_dispatch"])
def test_the_report_only_warns_unless_the_caller_says_otherwise(trigger: str) -> None:
    """No caller gets a new red run."""
    text = (WORKFLOWS / "container-published-rescan.yml").read_text(encoding="utf-8")
    assert yaml.safe_load(text)[True][trigger]["inputs"]["fail_on_fixed_ignore"]["default"] is False
