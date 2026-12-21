"""The age check looks at the registry image under the final stage (DOCKER-BUILD-006).

It once took the word after FROM. A stage alias, a ``--platform`` flag, or a
final ``scratch`` stage then gave the wrong image or no image at all.
"""

from __future__ import annotations

import datetime as dt
import os
import subprocess
from pathlib import Path

import image_refs
import pytest

SCRIPT = Path(__file__).resolve().parent / "check-base-image-age.sh"


@pytest.mark.parametrize(
    ("dockerfile", "build_args", "base"),
    [
        ("FROM a:1", "", "a:1"),
        ("FROM b:1 AS build\nFROM a:1", "", "a:1"),
        ("FROM a:1 AS base\nFROM b:1 AS tool\nFROM BASE", "", "a:1"),
        ("FROM a:1 AS one\nFROM one AS two\nFROM two", "", "a:1"),
        ("FROM --platform=$BUILDPLATFORM a:1 AS x", "", "a:1"),
        ("FROM b:1 AS build\nFROM scratch", "", ""),
        ("ARG V=1\nFROM a:${V}", "", "a:1"),
        ("ARG V=1\nFROM a:$V", "V=2\n# V=3", "a:2"),
        ('ARG BASE="a:1" OTHER=x\nFROM ${BASE}', "", "a:1"),
        ("FROM a:${V:-7}", "", "a:7"),
        ("ARG D=1\nFROM a:1${D:+-debug}", "", "a:1-debug"),
        ("# FROM c:1\nfrom \\\n  a:1 as x", "", "a:1"),
    ],
)
def test_final_base(dockerfile: str, build_args: str, base: str) -> None:
    """Aliases, flags, arguments, and continuations are resolved."""
    assert image_refs.final_base(dockerfile, build_args) == base


@pytest.mark.parametrize(
    ("dockerfile", "build_args"),
    [
        ("RUN true", ""),
        ("FROM ${V}", ""),
        ("ARG V\nFROM a:$V", ""),
        ("ARG V=1\nFROM $V", "V=${W}"),
    ],
)
def test_an_unknown_base_is_an_error(dockerfile: str, build_args: str) -> None:
    """A guess would check another image."""
    with pytest.raises(ValueError, match="FROM|ARG|substitution"):
        image_refs.final_base(dockerfile, build_args)


def age(work: Path, dockerfile: str, **env: str) -> subprocess.CompletedProcess[str]:
    """Run the check with a limit of 30 days."""
    (work / "Dockerfile").write_text(dockerfile)
    base = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(work / "log")}
    return subprocess.run(
        ["bash", str(SCRIPT), "Dockerfile", "30"],
        cwd=work,
        env={**base, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def days_ago(days: int) -> str:
    """Return a timestamp as docker prints it."""
    return (dt.datetime.now(dt.UTC) - dt.timedelta(days=days, minutes=5)).isoformat()


@pytest.mark.parametrize(("days", "code", "text"), [(1, 0, ""), (25, 0, "warning"), (31, 1, "31 days old")])
def test_the_limit(stub_docker: Path, days: int, code: int, text: str) -> None:
    """The last week before the limit warns."""
    result = age(
        stub_docker,
        "FROM --platform=linux/amd64 a:1 AS x\nFROM x",
        CREATED=days_ago(days),
    )
    assert result.returncode == code
    assert text in result.stderr
    assert "pull --quiet a:1" in (stub_docker / "log").read_text()


@pytest.mark.parametrize(
    "created",
    ["", "0001-01-01T00:00:00Z", "1970-01-01T00:00:00Z", "1980-01-01T00:00:00Z"],
)
def test_a_reproducible_build_uses_its_label(stub_docker: Path, created: str) -> None:
    """A date before 2000 is no build date. Without the label the age is unknown."""
    assert age(stub_docker, "FROM a:1", CREATED=created, LABEL=days_ago(1)).returncode == 0
    assert age(stub_docker, "FROM a:1", CREATED=created, LABEL=days_ago(40)).returncode == 1
    unknown = age(stub_docker, "FROM a:1", CREATED=created)
    assert unknown.returncode == 1
    assert "age is unknown" in unknown.stderr


def test_scratch_has_no_age_and_a_failed_pull_fails(stub_docker: Path) -> None:
    """Nothing is pulled for scratch."""
    assert age(stub_docker, "FROM a:1 AS b\nFROM scratch").returncode == 0
    assert (stub_docker / "log").read_text() == ""
    assert age(stub_docker, "FROM a:1", PULL_RC="1").returncode == 1
    assert age(stub_docker, "FROM a:$V").returncode == 1


def test_the_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A wrong call and a missing file are errors."""
    with pytest.raises(SystemExit):
        image_refs.main([])
    assert image_refs.main(["final-base", str(tmp_path / "none")]) == 1
    (tmp_path / "Dockerfile").write_text("FROM a:1")
    assert image_refs.main(["final-base", str(tmp_path / "Dockerfile")]) == 0
    assert capsys.readouterr().out == "a:1\n"
