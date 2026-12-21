"""Run the shell helpers with a stub docker that records its arguments."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent
STUB = """#!/bin/sh
echo "$*" >> "$LOG"
case "$*" in
*"up --wait"*) exit "${UP_RC:-0}" ;;
*"ps --all --quiet"*) echo c1 ;;
run*)
	for arg in "$@"; do
		case "${arg}" in
		*:/docker-config:ro) cat "${arg%%:*}/config.json" > "$LOG.config" 2>/dev/null ;;
		esac
	done
	;;
esac
exit 0
"""


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A workspace with the docker stub first on PATH."""
    stub = tmp_path / "bin" / "docker"
    stub.parent.mkdir()
    stub.write_text(STUB)
    stub.chmod(0o755)
    (tmp_path / "compose.yml").write_text("services: {}\n")
    return tmp_path


def run(work: Path, *command: str, **env: str) -> tuple[int, str]:
    """Run a helper and return its exit code and the docker calls."""
    log = work / "log"
    log.write_text("")
    base = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(log), "HOME": str(work)}
    result = subprocess.run(
        command, cwd=work, env={**base, **env}, capture_output=True, text=True, check=False
    )
    return result.returncode, log.read_text()


def test_smoke_prints_logs_before_it_removes_a_failed_stack(work: Path) -> None:
    """The cleanup deletes the only message that names the cause."""
    script = str(SCRIPTS / "compose-smoke.sh")
    code, log = run(work, "bash", script, COMPOSE_FILES="compose.yml", UP_RC="1")
    assert code == 1
    assert log.index("logs --no-color --tail 100") < log.index("down --remove-orphans")
    assert "inspect" in log
    assert log.count("down --remove-orphans") == 1


def test_smoke_prints_no_logs_for_a_healthy_stack(work: Path) -> None:
    """A passing run stays short."""
    code, log = run(work, "bash", str(SCRIPTS / "compose-smoke.sh"), COMPOSE_FILES="compose.yml")
    assert code == 0
    assert "logs" not in log
    assert log.count("down --remove-orphans") == 1


def test_signature_check_keeps_the_token_out_of_the_arguments(work: Path) -> None:
    """The token reaches cosign through a config file that is removed afterwards."""
    script = str(SCRIPTS / "verify-image-signature.sh")
    token = "not-a-real-token"
    image = "ghcr.io/o/i@sha256:1"
    code, log = run(work, "sh", script, image, "^https://x/", "signature", REGISTRY_TOKEN=token)
    assert code == 0
    assert token not in log
    assert '"ghcr.io":{"auth":' in (work / "log.config").read_text()
    assert list(work.glob("cosign-config.*")) == []


@pytest.mark.parametrize(("outcome", "code"), [("success", 0), ("skipped", 0), ("cancelled", 1), ("failure", 1)])
def test_gate_aggregate(work: Path, outcome: str, code: int) -> None:
    """A cancelled step did not finish, so it is a finding (CI-035)."""
    assert run(work, "bash", str(SCRIPTS / "gate-aggregate.sh"), f"scan={outcome}")[0] == code


def test_dockle_scans_a_digest_through_a_local_tag(work: Path) -> None:
    """Dockle cannot read a digest reference from the docker daemon."""
    image = f"ghcr.io/a/b@sha256:{'0' * 64}"
    _, log = run(work, "sh", str(SCRIPTS / "dockle-image.sh"), image)
    scan = next(line for line in log.splitlines() if line.startswith("run "))
    assert f"tag {image} dockle-target:" in log
    assert image not in scan
    assert "rmi dockle-target:" in log


def test_dockle_scans_a_tag_directly(work: Path) -> None:
    """A tag needs no copy, so the script leaves the daemon alone."""
    _, log = run(work, "sh", str(SCRIPTS / "dockle-image.sh"), "ghcr.io/a/b:1")
    assert "ghcr.io/a/b:1" in log
    assert "dockle-target" not in log


def test_scan_gives_grype_the_go_symbols(work: Path) -> None:
    """Grype reads the Syft JSON, and the results folder does not keep it."""
    for name in ("syft", "grype"):
        stub = work / "bin" / name
        stub.write_text(
            f'#!/bin/sh\necho "{name} symbols=${{SYFT_GOLANG_CAPTURE_SYMBOLS:-}} $*" >> "$LOG"\n'
            'for arg in "$@"; do case "${arg}" in *=*.json) : > "${arg#*=}" ;; esac; done\n'
        )
        stub.chmod(0o755)
    script = str(SCRIPTS / "scan-image.sh")
    env = {"IMAGE": "a:1", "PKG_TYPES": "library", "SEV": "high"}
    code, syft = run(work, "bash", script, "syft", **env)
    assert code == 0
    assert "symbols=all" in syft
    assert ",go " in syft
    code, grype = run(work, "bash", script, "grype", **env)
    assert code == 0
    assert "sbom:scan-results/sbom.syft.json" in grype
    assert sorted(path.name for path in (work / "scan-results").iterdir()) == [
        "grype.json",
        "sbom.cdx.json",
        "sbom.spdx.json",
    ]
