"""Shared fixture: a workspace with a docker stub that records its arguments."""

from __future__ import annotations

from pathlib import Path

import pytest

STUB = """#!/bin/sh
echo "$*" >> "$LOG"
case "$*" in
pull*) exit "${PULL_RC:-0}" ;;
*"--format {{.Created}}"*) echo "${CREATED:-}" ;;
*"opencontainers.image.created"*) echo "${LABEL:-<no value>}" ;;
esac
exit 0
"""


@pytest.fixture
def stub_docker(tmp_path: Path) -> Path:
    """A workspace with the docker stub first on PATH."""
    stub = tmp_path / "bin" / "docker"
    stub.parent.mkdir()
    stub.write_text(STUB)
    stub.chmod(0o755)
    (tmp_path / "log").write_text("")
    return tmp_path
