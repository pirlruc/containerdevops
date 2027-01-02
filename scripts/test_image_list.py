"""The image list has every image of the Compose files and Dockerfiles (DOCKER-SEC-001)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import image_refs
import pytest
import yaml
from workflow_step import WORKFLOWS, run_step

D = "@sha256:" + "a" * 64


@pytest.fixture
def compose(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Replace docker compose: a file name is a key of the services below."""
    services = {
        "good.yml": {
            "web": {"image": f"web{D}"},
            "own": {"image": "own", "build": {}},
            "tool": {"image": f"tool{D}"},
        },
        "loose.yml": {"web": {"image": "web:1"}},
        "built.yml": {"own": {"build": {}}},
        "empty.yml": None,
    }
    calls: list[list[str]] = []

    def run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        name = command[command.index("-f") + 1]
        if name not in services:
            return subprocess.CompletedProcess(command, 1, "", "no such file")
        return subprocess.CompletedProcess(command, 0, json.dumps({"services": services[name]}), "")

    monkeypatch.setattr(image_refs.subprocess, "run", run)
    return calls


def test_every_image_is_listed_once(
    compose: list[list[str]], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """All profiles count. A stage alias, scratch, and a built service do not."""
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text(f"FROM base{D} AS a\nFROM a AS b\nFROM web{D}\nFROM scratch\n")
    arguments = [
        "list",
        "--compose",
        "# note\ngood.yml | sample.env\n\ngood.yml",
        "--dockerfiles",
        str(dockerfile),
    ]
    assert image_refs.main(arguments) == 0
    assert capsys.readouterr().out.splitlines() == [f"web{D}", f"tool{D}", f"base{D}"]
    assert compose[0][2:6] == ["--env-file", "sample.env", "--profile", "*"]
    assert "--env-file" not in compose[1]


def test_an_image_that_only_a_copy_uses_is_listed() -> None:
    """The build pulls it, so its findings count. A stage, a number, and a shell flag do not."""
    text = f"""ARG TOOL=tool{D}
FROM base{D} AS Build
COPY --chown=1:1 --from=files{D} /a /b
RUN --mount=type=cache,target=/c --mount=type=bind,from=mounted{D},source=/x \\
    cp --from=other /a /b
copy --from=${{TOOL}} /a /b
FROM scratch
COPY --from=build /a /b
COPY --from=0 /a /b
"""
    assert image_refs.dockerfile_images(text) == [f"base{D}", f"files{D}", f"mounted{D}", f"tool{D}"]


@pytest.mark.parametrize(
    ("files", "problem"),
    [
        ("loose.yml", "web:1 has no digest"),
        ("none.yml", "no such file"),
        ("built.yml", "no file names a registry image"),
        ("empty.yml", "no file names a registry image"),
        ("", "no file names a registry image"),
    ],
)
def test_a_list_that_would_miss_an_image_fails(
    compose: list[list[str]],
    capsys: pytest.CaptureFixture[str],
    files: str,
    problem: str,
) -> None:
    """An empty list is an error too (CI-035)."""
    assert image_refs.main(["list", "--compose", files]) == 1
    assert problem in capsys.readouterr().err


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("", ""),
        ("src=../src", ""),
        (f"base=docker-image://x{D}", ""),
        (f"repo=https://github.com/x/y.git#{'a' * 40}:sub", ""),
        ("src", "is not name=source"),
        ("base=docker-image://x:1", "no digest"),
        ("repo=https://github.com/x/y.git#main", "needs #<commit>"),
        ("repo=git@github.com:x/y.git", "needs #<commit>"),
    ],
)
def test_a_named_context_is_pinned(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    line: str,
    problem: str,
) -> None:
    """A context that can change without a commit fails (DOCKER-BUILD-003)."""
    monkeypatch.setenv("BUILD_CONTEXTS", line)
    assert image_refs.main(["contexts"]) == int(bool(problem))
    assert problem in capsys.readouterr().out


def test_a_quoted_default_is_one_value() -> None:
    """``ARG TITLE="My App"`` holds one value, and the next name on the line is read too."""
    lines = image_refs.instructions(f'ARG TITLE="My App" TOOL=tool{D}\nFROM base{D}\n')
    assert image_refs.global_args(lines) == {"TITLE": "My App", "TOOL": f"tool{D}"}


def test_list_reads_the_build_arguments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A caller names the base with BUILD_ARGS, as the build does."""
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text("ARG CI_BASE\nFROM ${CI_BASE}\n")
    monkeypatch.setenv("BUILD_ARGS", f"CI_BASE=base{D}")
    assert image_refs.main(["list", "--dockerfiles", str(dockerfile)]) == 0
    assert capsys.readouterr().out.splitlines() == [f"base{D}"]


@pytest.mark.parametrize("trigger", ["workflow_call", "workflow_dispatch"])
def test_the_compose_rescan_takes_build_arguments(trigger: str) -> None:
    """A trigger without the input would pass nothing without a word."""
    text = (WORKFLOWS / "container-compose-rescan.yml").read_text(encoding="utf-8")
    item = yaml.safe_load(text)[True][trigger]["inputs"]["build_args"]
    assert (item["type"], item["default"]) == ("string", "")


def test_the_compose_rescan_lists_a_base_from_a_build_argument(tmp_path: Path) -> None:
    """The step that lists the images gets ``build_args`` as ``BUILD_ARGS`` (DOCKER-SEC-001)."""
    text = (WORKFLOWS / "container-compose-rescan.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(text)["jobs"]["images"]["steps"]
    item = next(step for step in steps if step.get("name") == "List the images")
    assert item["env"].get("BUILD_ARGS") == "${{ inputs.build_args }}"
    (tmp_path / "_containerdevops").mkdir()
    (tmp_path / "_containerdevops" / "scripts").symlink_to(Path(__file__).resolve().parent)
    (tmp_path / "Dockerfile").write_text("ARG CI_BASE\nFROM ${CI_BASE}\n")
    code, output = run_step(
        tmp_path,
        item["run"],
        COMPOSE_FILES="",
        DOCKERFILES="Dockerfile",
        BUILD_ARGS=f"CI_BASE=base{D}",
        RUNNER_TEMP=str(tmp_path),
    )
    assert code == 0, output
    assert (tmp_path / "images").read_text().splitlines() == [f"base{D}"]
