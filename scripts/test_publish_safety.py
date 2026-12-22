"""A publish must not lose an image, skip its signature, or miss a change (CDO-PUBSAFE-001)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
import yaml
from workflow_step import WORKFLOWS, run_step, step

CHILD = "sha256:" + "a" * 64
INDEX = "sha256:" + "b" * 64
OTHER = "sha256:" + "c" * 64
HANDOFF = "ci-run-1-app"

GH = """#!/bin/sh
echo "gh $*" >> "$LOG"
case "$*" in
*DELETE*) exit 0 ;;
esac
[ -z "$GH_FAIL" ] || { echo "$GH_FAIL" >&2; exit 1; }
[ -z "$GH_DATA" ] || { printf '%s' "$GH_DATA"; exit 0; }
while [ "$1" != --jq ]; do shift; done
printf '%s' "$VERSIONS" | jq -r "$2"
"""
DOCKER = """#!/bin/sh
echo "docker $*" >> "$LOG"
case "$*" in
*inspect*) for last; do :; done; file="$MANIFESTS/${last#*@sha256:}"; cat "$file" ;;
esac
"""


@pytest.fixture
def registry(tmp_path: Path) -> Path:
    """A workspace with stubs for gh and docker, and a folder of manifests."""
    for name, text in (("gh", GH), ("docker", DOCKER)):
        stub = tmp_path / "bin" / name
        stub.parent.mkdir(exist_ok=True)
        stub.write_text(text)
        stub.chmod(0o755)
    (tmp_path / "log").write_text("")
    (tmp_path / "manifests").mkdir()
    return tmp_path


def versions(*rows: tuple[int, str, list[str]]) -> str:
    """Return the package versions as the GitHub API lists them."""
    return json.dumps([{"id": i, "name": n, "metadata": {"container": {"tags": t}}} for i, n, t in rows])


def clean(work: Path, listed: str, **env: str) -> tuple[int, str, bool]:
    """Run the cleanup and return its code, its output, and whether it deleted something."""
    script = step("container-handoff-cleanup.yml", "cleanup", "Delete ephemeral")
    base = {"OWNER": "me", "PKG": "app", "TAG": HANDOFF, "GH_TOKEN": "x", "ACTOR": "me", "REGISTRY": "ghcr.io"}
    base |= {"MANIFESTS": str(work / "manifests"), "GH_FAIL": "", "GH_DATA": "", "VERSIONS": listed}
    code, output = run_step(work, script, **{**base, **env})
    return code, output, "DELETE" in (work / "log").read_text()


def manifest(work: Path, digest: str, *children: str) -> None:
    """Store an index with its children."""
    text = json.dumps({"manifests": [{"digest": child} for child in children]})
    (work / "manifests" / digest.removeprefix("sha256:")).write_text(text)


def test_cleanup_keeps_a_manifest_that_a_tagged_index_needs(registry: Path) -> None:
    """The handoff version has one tag only, and latest points to an index over it."""
    manifest(registry, INDEX, CHILD)
    code, output, deleted = clean(registry, versions((1, CHILD, [HANDOFF]), (2, INDEX, ["latest", "1.0.0"])))
    assert (code, deleted) == (0, False), output
    assert "latest" in output


def test_cleanup_deletes_an_unused_manifest(registry: Path) -> None:
    """Signatures and other images do not keep it."""
    manifest(registry, INDEX, OTHER)
    listed = versions((1, CHILD, [HANDOFF]), (2, INDEX, ["latest"]), (3, OTHER, [f"sha256-{'a' * 64}"]), (4, OTHER, []))
    code, output, deleted = clean(registry, listed)
    assert (code, deleted) == (0, True), output


def test_cleanup_stops_when_an_index_cannot_be_read(registry: Path) -> None:
    """An unreadable index can be the one that needs the manifest."""
    code, output, deleted = clean(registry, versions((1, CHILD, [HANDOFF]), (2, INDEX, ["latest"])))
    assert code != 0 and not deleted, output


def test_cleanup_keeps_a_version_with_a_second_tag(registry: Path) -> None:
    """A retag of an index adds the tag to the same version."""
    code, output, deleted = clean(registry, versions((1, CHILD, [HANDOFF, "1.0.0"])))
    assert (code, deleted) == (0, False), output


@pytest.mark.parametrize(("error", "code"), [("HTTP 404", 0), ("HTTP 500", 1)])
def test_cleanup_without_a_list(registry: Path, error: str, code: int) -> None:
    """Only a missing package means that nothing is left to delete."""
    assert clean(registry, "[]", GH_FAIL=error)[0] == code


@pytest.mark.parametrize(
    ("data", "error", "code", "public"),
    [("public", "", 0, "true"), ("private", "", 0, "false"), ("", "HTTP 500", 1, None), ("null", "", 1, None)],
)
def test_the_visibility_comes_from_the_api(registry: Path, data: str, error: str, code: int, public: str | None) -> None:
    """A schedule has no repository in its event. An unknown visibility must not turn the signature off."""
    script = step("container-image-pipeline.yml", "settings", "Read the visibility")
    done, output = run_step(registry, script, GH_TOKEN="x", GITHUB_REPOSITORY="me/app", GH_DATA=data, GH_FAIL=error)
    assert (done != 0) == bool(code), output
    assert (f"public={public}" in (registry / "output").read_text()) == (public is not None)


def test_no_schedule_path_reads_the_repository_of_the_event() -> None:
    """Both fields are empty on a schedule, so the expression is false without an error."""
    allowed = "github.event_name == 'schedule' ||"
    for path in WORKFLOWS.glob("*.yml"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if re.search(r"github\.event\.repository\.(visibility|default_branch)", line):
                assert allowed in line, f"{path.name}: {line.strip()}"


def git(work: Path, *args: str) -> None:
    """Run git in the workspace."""
    identity = ("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false")
    subprocess.run(["git", *identity, *args], cwd=work, check=True, capture_output=True)


@pytest.fixture
def history(registry: Path) -> Path:
    """v1.0.0 has an image. v1.1.0 changes it and was never published. v1.2.0 and v1.3.0 change other files."""
    git(registry, "init", "-q")
    for tag, name in (("v1.0.0", "img/a"), ("v1.1.0", "img/b"), ("v1.2.0", "x"), ("v1.3.0", "y")):
        path = registry / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(tag)
        git(registry, "add", "img", *([name] if "/" not in name else []))
        git(registry, "commit", "-q", "-m", tag)
        git(registry, "tag", "-a", tag, "-m", tag)
    return registry


@pytest.mark.parametrize(
    ("published", "change", "run"),
    [
        ("1.0.0 1.0.0-debian 1.0.0-alpine", {}, "true"),
        ("1.2.0 1.2.0-debian 1.2.0-alpine 1.0.0 1.0.0-debian 1.0.0-alpine", {}, "false"),
        ("1.2.0 1.2.0-debian 1.0.0 1.0.0-debian 1.0.0-alpine", {}, "true"),
        ("1.2.0 1.2.0-debian", {"INCLUDE_ALPINE": "false"}, "false"),
        ("1.2.0", {"PROFILE": "service"}, "false"),
        ("latest", {}, "true"),
        ("", {"GH_FAIL": "HTTP 404"}, "true"),
        ("", {"GH_FAIL": "HTTP 500"}, ""),
        ("1.2.0 1.2.0-debian 1.2.0-alpine", {"RELEASE_PATHS": "typo/"}, ""),
        ("1.2.0 1.2.0-debian 1.2.0-alpine", {"RELEASE_PATHS": "  \n"}, "true"),
        ("1.2.0 1.2.0-debian 1.2.0-alpine", {"EVENT": "schedule"}, "true"),
    ],
)
def test_the_scope_starts_at_the_last_published_image(
    history: Path, published: str, change: dict[str, str], run: str
) -> None:
    """The previous tag can have no image, or only one variant."""
    base = {"EVENT": "release", "TAG": "v1.3.0", "RELEASE_PATHS": "img/\n", "OWNER": "me", "IMAGE_NAME": "app"}
    base |= {"PROFILE": "toolchain", "INCLUDE_ALPINE": "true", "DEBIAN_SUFFIX": "-debian", "GH_TOKEN": "x", "GH_FAIL": ""}
    base |= {"GH_DATA": "\n".join(published.split()) + "\n", "GITHUB_STEP_SUMMARY": str(history / "summary")}
    script = step("container-image-pipeline.yml", "settings", "Compare with the last published image")
    code, output = run_step(history, script, **{**base, **change})
    assert (code == 0) == bool(run), output
    assert (history / "output").read_text().strip() == (f"run={run}" if run else ""), output


@pytest.mark.parametrize("name", ["container-lint.yml", "container-devcontainer.yml"])
def test_every_file_input_is_in_the_group(name: str) -> None:
    """Two calls with other dockerfiles cancelled each other (CI-058)."""
    workflow = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    for value in ("dockerfile", "dockerfiles", "concurrency_suffix"):
        assert re.search(rf"inputs\.{value}\b", workflow["concurrency"]["group"]), value


def test_nested_calls_get_every_file_input() -> None:
    """The group of the called workflow has the same gap."""
    jobs = yaml.safe_load((WORKFLOWS / "container-lint.yml").read_text(encoding="utf-8"))["jobs"]
    for job in ("infra", "secrets"):
        assert "inputs.dockerfiles" in jobs[job]["with"]["concurrency_suffix"]
        assert "inputs.concurrency_suffix" in jobs[job]["with"]["concurrency_suffix"]


@pytest.mark.parametrize(
    ("blocking", "verify", "code", "level"),
    [("false", "false", 0, "::warning::"), ("true", "false", 1, "::error::"), ("false", "true", 1, "::error::")],
)
def test_a_rescan_says_that_it_checked_nothing(registry: Path, blocking: str, verify: str, code: int, level: str) -> None:
    """An advisory rescan only printed a line, also when it had to verify a signature (CI-035)."""
    (registry / "bin" / "docker").write_text("#!/bin/sh\nexit 1\n")
    summary = registry / "summary"
    env = {"IMAGE": "ghcr.io/me/app", "BLOCKING": blocking, "VERIFY": verify, "GITHUB_STEP_SUMMARY": str(summary)}
    done, output = run_step(registry, step("container-published-rescan.yml", "probe", "Probe the image"), **env)
    assert done == code, output
    assert level in output
    assert "ghcr.io/me/app" in summary.read_text()


@pytest.mark.parametrize(("name", "job"), [("container-scan.yml", "upload-sarif"), ("container-iac.yml", "upload-sarif")])
def test_a_failed_upload_is_reported(registry: Path, name: str, job: str) -> None:
    """The steps continue on an error, so nothing showed that code scanning had old results."""
    summary = registry / "summary"
    script = step(name, job, "Report a failed upload")
    for download, upload in (("success", "success"), ("success", "failure"), ("failure", "skipped"), ("success", "skipped")):
        env = {"DOWNLOAD": download, "UPLOAD": upload, "GITHUB_STEP_SUMMARY": str(summary)}
        code, output = run_step(registry, script, **env)
        assert code == 0
        assert ("::warning::" in output) == (upload != "success")


def test_a_smoke_project_is_unique_for_each_call() -> None:
    """Two calls of one run share a self-hosted Docker engine."""
    steps = yaml.safe_load((WORKFLOWS / "container-compose-smoke.yml").read_text(encoding="utf-8"))["jobs"]["smoke"]["steps"]
    smoke = next(item for item in steps if item.get("id") == "smoke")
    assert "inputs.concurrency_suffix" in smoke["env"]["COMPOSE_PROJECT"]
    assert any("docker logout" in item.get("run", "") and "always()" in item["if"] for item in steps)


def test_the_local_check_uses_the_versions_of_ci() -> None:
    """The image tags and the installer drifted apart."""
    scripts = WORKFLOWS.parents[1] / "scripts"
    pins = dict(re.findall(r"^([A-Z]+)_VERSION=.*:-([\d.]+)\}", (scripts / "install-container-tools.sh").read_text(), re.MULTILINE))
    local = (scripts / "check-container-local.sh").read_text()
    for tool, image in {
        "HADOLINT": "hadolint/hadolint:v",
        "TRIVY": "aquasec/trivy:",
        "DIVE": "wagoodman/dive:v",
        "CST": "container-structure-test:",
    }.items():
        found = set(re.findall(rf"{re.escape(image)}([\d.]+\d)\S*@sha256:[0-9a-f]{{64}}", local))
        assert found == {pins[tool]}, tool


def test_the_local_check_runs_grype_as_the_scan_job() -> None:
    """The local check runs the Syft and Grype commands of the scan job with the pinned tools."""
    scripts = WORKFLOWS.parents[1] / "scripts"
    local = (scripts / "check-container-local.sh").read_text()
    assert "INSTALL_ONLY=syft,grype bash \"${ROOT}/scripts/install-container-tools.sh\"" in local
    assert 'DOCKER_HOST="${DAEMON}" bash "${ROOT}/scripts/scan-image.sh" syft' in local
    assert 'SEV="${SEV}" bash "${ROOT}/scripts/scan-image.sh" grype' in local
    scan = step("container-scan.yml", "scan", "Grype (SBOM)")
    assert "scan-image.sh grype" in scan
