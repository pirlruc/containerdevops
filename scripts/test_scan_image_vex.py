"""The scan falls back to the unfiltered result when the filter is not usable."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from test_vendor_vex import REBUILT, document

SCRIPTS = Path(__file__).resolve().parent
TRIVY = """#!/bin/sh
echo "$*" >> "$LOG"
out="" vex=""
for arg in "$@"; do
	[ "$last" = "--output" ] && out="$arg"
	[ "$arg" = "--vex" ] && vex=1
	last="$arg"
done
case "$1 $*" in
"image "*"--format sarif"*) echo unfiltered > "$out" ;;
"image "*"--format json"*) if [ -n "$vex" ]; then cp "$AFTER" "$out"; else cp "$BEFORE" "$out"; fi ;;
"image "*) exit 1 ;;
"convert "*"--format sarif"*) echo filtered > "$out" ;;
"convert "*) exit "${LEFT:-0}" ;;
esac
"""


def scan(work: Path, fetch_code: int, stated: bool, **env: str) -> subprocess.CompletedProcess[str]:
    """Run scan-image.sh with a stub Trivy and a stub download."""
    (work / "bin").mkdir()
    (work / "log").write_text("")
    (work / "bin" / "trivy").write_text(TRIVY)
    (work / "bin" / "trivy").chmod(0o755)
    for name in ("scan-image.sh", "vendor_vex.py"):
        (work / name).write_text((SCRIPTS / name).read_text())
    helper = (work / "vendor_vex.py").read_text()
    offline = f"    if options.command == 'fetch':\n        return {fetch_code}\n"
    (work / "vendor_vex.py").write_text(helper.replace("    try:\n        count", offline + "    try:\n        count"))
    (work / "before.json").write_text(json.dumps(document([REBUILT])))
    (work / "after.json").write_text(json.dumps(document([], *([(REBUILT, "not_affected")] if stated else []))))
    base = {
        "PATH": f"{work / 'bin'}:{os.environ['PATH']}",
        "HOME": str(work),
        "LOG": str(work / "log"),
        "BEFORE": str(work / "before.json"),
        "AFTER": str(work / "after.json"),
        "IMAGE": "a:1",
        "SEV": "HIGH",
        "IGNOREFILE": "none",
        "VENDOR_VEX": "true",
    }
    return subprocess.run(
        ["bash", "scan-image.sh", "trivy"], cwd=work, env={**base, **env}, capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize("left", [0, 1])
def test_the_filtered_result_replaces_the_sarif(tmp_path: Path, left: int) -> None:
    """The exit code follows the findings that are left."""
    result = scan(tmp_path, 0, True, LEFT=str(left))
    assert result.returncode == left, result.stderr
    assert (tmp_path / "scan-results" / "trivy.sarif").read_text() == "filtered\n"
    assert (tmp_path / "scan-results" / "hidden.json").exists()


@pytest.mark.parametrize(("fetch_code", "stated"), [(1, True), (0, False)], ids=["no data", "not covered"])
def test_the_unfiltered_result_stays(tmp_path: Path, fetch_code: int, stated: bool) -> None:
    """The job warns, and the findings count."""
    result = scan(tmp_path, fetch_code, stated)
    assert result.returncode == 1
    assert "::warning::" in result.stdout
    assert (tmp_path / "scan-results" / "trivy.sarif").read_text() == "unfiltered\n"
    assert not (tmp_path / "scan-results" / "hidden.json").exists()


def test_the_default_scan_has_no_filter(tmp_path: Path) -> None:
    """A blocking scan runs the same two commands as before."""
    scan(tmp_path, 0, True, VENDOR_VEX="")
    log = (tmp_path / "log").read_text()
    assert "--vex" not in log
    assert len(log.splitlines()) == 2


def test_an_ignore_file_and_the_filter_do_not_mix(tmp_path: Path) -> None:
    """Two sources of hidden findings could not be told apart."""
    assert scan(tmp_path, 0, True, IGNOREFILE="").returncode == 2
