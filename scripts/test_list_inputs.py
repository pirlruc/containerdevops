"""List inputs are read whole, with each entry passed on (CDO-LISTALL-001).

``read -ra`` stops at the first line break, so a list from a YAML block lost every
line after the first and the gate counted fewer files than it was given. KICS
also scans only the first path after one ``-p`` and excludes only the first path
after one ``-e``, so even a comma list checked one entry. Each entry now gets its
own flag.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from workflow_step import run_step, step

SCRIPTS = Path(__file__).resolve().parent


def test_kics_gets_one_flag_per_path_and_exclude(stub_docker: Path) -> None:
    """Commas and line breaks both separate entries."""
    env = {"KICS_PATHS": "a,b\nc", "KICS_EXCLUDE": "x\ny, z", "KICS_CONFIG": ".github/kics.config", "FAIL_ON": "high", "KICS_IMAGE": "kics"}
    code, output = run_step(stub_docker, step("container-iac.yml", "iac", "KICS scan"), **env)
    assert code == 0, output
    log = (stub_docker / "log").read_text()
    assert "-p /src/a -p /src/b -p /src/c " in log
    assert "-e /src/x -e /src/y -e /src/z " in log


def test_compose_config_reads_every_file_and_env_file(stub_docker: Path) -> None:
    """Each Compose file is validated with every env file."""
    env = {"COMPOSE_STACKS": "", "COMPOSE_FILES": "a.yml\nb.yml", "COMPOSE_ENV_FILES": "one.env\ntwo.env"}
    code, output = run_step(stub_docker, step("container-iac.yml", "iac", "Compose config"), **env)
    assert code == 0, output
    lines = (stub_docker / "log").read_text().splitlines()
    assert lines == [f"compose --env-file one.env --env-file two.env -f {name} config --quiet" for name in ("a.yml", "b.yml")]


def test_compose_gates_get_every_file(stub_docker: Path) -> None:
    """The gate script is given each file of the list."""
    gates = stub_docker / "_containerdevops" / "scripts" / "check-compose-gates.sh"
    gates.parent.mkdir(parents=True)
    gates.write_text('printf "%s\\n" "$@" > "$GITHUB_WORKSPACE/args"\n')
    env = {"COMPOSE_STACKS": "", "COMPOSE_FILES": "a.yml\nb.yml c.yml", "COMPOSE_ENV_FILES": ""}
    code, output = run_step(stub_docker, step("container-iac.yml", "iac", "Compose gates"), **env)
    assert code == 0, output
    assert (stub_docker / "args").read_text().split() == ["a.yml", "b.yml", "c.yml"]


def test_verify_multiarch_checks_every_platform_line(stub_docker: Path) -> None:
    """A platform on the second line that the index lacks fails."""
    index = json.dumps({"manifests": [{"platform": {"os": "linux", "architecture": "amd64"}}]})
    stub = stub_docker / "bin" / "docker"
    stub.write_text(f"#!/bin/sh\ncase \"$*\" in *imagetools*) echo '{index}' ;; esac\nexit 0\n")
    result = subprocess.run(
        ["bash", str(SCRIPTS / "verify-multiarch.sh"), "img@sha256:x", "linux/amd64\nlinux/arm64"],
        env={"PATH": f"{stub_docker / 'bin'}:/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "platform linux/arm64 missing" in result.stderr
