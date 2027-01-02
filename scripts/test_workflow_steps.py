"""Steps of the reusable workflows fail when their input leaves nothing to check (CI-035)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from workflow_step import WORKFLOWS, run_step, step

ONE = "no variant writes the unsuffixed tag"
TWO = "both variants write the unsuffixed tag"


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({}, ""),
        ({"OWNER": "debian"}, ""),
        ({"INCLUDE_ALPINE": "false", "DEBIAN_SUFFIX": ""}, ""),
        ({"INCLUDE_ALPINE": "false", "OWNER": "debian"}, ""),
        ({"INCLUDE_ALPINE": "false"}, ONE),
        ({"DEBIAN_SUFFIX": ""}, TWO),
        ({"OWNER": "ubuntu"}, "must be alpine or debian"),
        ({"DEBIAN_SUFFIX": "-alpine"}, "the Alpine suffix"),
        ({"DOCKERFILE_ALPINE": ""}, "needs dockerfile_alpine"),
        ({"DESCRIPTION_ALPINE": ""}, "needs description_alpine"),
        ({"IMAGE_NAME": "x-alpine"}, "must not end in -alpine"),
        ({"DOCKERHUB_IMAGE": "", "OVERVIEW": "false"}, ""),
        ({"OVERVIEW": "false"}, "dockerhub_image needs dockerhub_readme"),
        ({"PROFILE": "other"}, "profile must be toolchain or service"),
        (
            {
                "PROFILE": "service",
                "OVERVIEW": "false",
                "DOCKERFILE_ALPINE": "",
                "DESCRIPTION_ALPINE": "",
            },
            "",
        ),
    ],
)
def test_one_variant_owns_the_unsuffixed_tag(stub_docker: Path, change: dict[str, str], problem: str) -> None:
    """The defaults are valid with an Alpine Dockerfile."""
    base = {
        "IMAGE_NAME": "x",
        "INCLUDE_ALPINE": "true",
        "OWNER": "alpine",
        "DEBIAN_SUFFIX": "-debian",
        "DOCKERFILE_ALPINE": "Dockerfile.alpine",
        "DESCRIPTION_ALPINE": "text",
        "PROFILE": "toolchain",
        "DOCKERHUB_IMAGE": "o/x",
        "OVERVIEW": "true",
    }
    script = step("container-image-pipeline.yml", "settings", "Check the variant settings")
    code, output = run_step(stub_docker, script, **{**base, **change})
    assert code == (1 if problem else 0), output
    assert problem in output


@pytest.mark.parametrize(
    ("dockerfile", "allow", "code"),
    [("typo", "false", 1), ("typo", "true", 0), ("Dockerfile", "false", 0)],
)
def test_a_missing_devcontainer_fails(stub_docker: Path, dockerfile: str, allow: str, code: int) -> None:
    """The step passed and nothing was linted."""
    (stub_docker / "Dockerfile").write_text("FROM a:1")
    script = step("container-devcontainer.yml", "devcontainer", "Require Dockerfile")
    assert (
        run_step(
            stub_docker,
            script,
            DOCKERFILE=dockerfile,
            DOCKERFILES="",
            ALLOW_MISSING=allow,
        )[0]
        == code
    )


@pytest.mark.parametrize("name", ["Compose config", "Compose gates"])
@pytest.mark.parametrize(
    ("stacks", "files", "code"),
    [
        ("# none\n\n", "", 1),
        ("", "  ", 1),
        ("a.yml\n", "", 0),
        ("a.yml|a.env\n", "", 0),
        ("", "a.yml", 0),
    ],
)
def test_a_list_without_a_compose_file_fails(stub_docker: Path, name: str, stacks: str, files: str, code: int) -> None:
    """Comments and blanks are not a stack."""
    gates = stub_docker / "_containerdevops" / "scripts" / "check-compose-gates.sh"
    gates.parent.mkdir(parents=True)
    gates.write_text('[ "$#" -gt 0 ]\n')
    env = {"COMPOSE_STACKS": stacks, "COMPOSE_FILES": files, "COMPOSE_ENV_FILES": ""}
    assert run_step(stub_docker, step("container-iac.yml", "iac", name), **env)[0] == code


@pytest.mark.parametrize(("config", "code"), [("typo.yaml", 1), (".github/kics.config", 0)])
def test_a_named_kics_config_must_exist(stub_docker: Path, config: str, code: int) -> None:
    """The default path stays optional."""
    env = {
        "KICS_PATHS": ".",
        "KICS_EXCLUDE": "",
        "FAIL_ON": "high",
        "KICS_IMAGE": "kics",
    }
    assert (
        run_step(
            stub_docker,
            step("container-iac.yml", "iac", "KICS scan"),
            KICS_CONFIG=config,
            **env,
        )[0]
        == code
    )


@pytest.mark.parametrize(
    ("scan", "prefixes", "identity", "problem"),
    [
        ("true", "", "", ""),
        ("false", "ghcr.io/x", "^https://github.com/x/", ""),
        ("false", "", "", "nothing is checked"),
        ("true", "ghcr.io/x", "", "needs certificate_identity_regexp"),
    ],
)
def test_a_rescan_checks_something(stub_docker: Path, scan: str, prefixes: str, identity: str, problem: str) -> None:
    """A signature of anybody is no check, and neither is a call without any."""
    script = step("container-compose-rescan.yml", "images", "Check the inputs")
    code, output = run_step(stub_docker, script, RUN_SCAN=scan, VERIFY_PREFIXES=prefixes, IDENTITY=identity)
    assert code == (1 if problem else 0), output
    assert problem in output


WORKFLOWS_WITH_SCRIPTS = {
    "container-build.yml": 1,
    "container-compose-rescan.yml": 1,
    "container-compose-smoke.yml": 1,
    "container-devcontainer.yml": 1,
    "container-iac.yml": 1,
    "container-lint.yml": 1,
    "container-publish.yml": 1,
    "container-published-rescan.yml": 2,
    "container-registry-sweep.yml": 2,
    "container-scan.yml": 1,
}
GUARD = "Require an immutable scripts_ref (CI-034)"
JOB = '{\n  "workflow_repository": "pirlruc/containerdevops",\n  "workflow_sha": "a"\n}'


def guards() -> dict[str, list[str]]:
    """Return the guard scripts of each workflow, and fail for a checkout without one before it."""
    found: dict[str, list[str]] = {}
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for name, job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].items():
            script = ""
            for item in job.get("steps", []):
                if item.get("name") == GUARD:
                    script = item["run"]
                elif "inputs.scripts_ref" in str(item.get("with", {}).get("ref", "")):
                    assert script, f"{path.name}: job {name} checks out scripts_ref without a guard"
                    found.setdefault(path.name, []).append(script)
    return found


def test_every_scripts_checkout_has_the_same_guard() -> None:
    """A branch name could move under a job that holds a secret (CI-034)."""
    found = guards()
    assert {name: len(items) for name, items in found.items()} == WORKFLOWS_WITH_SCRIPTS
    assert len({item for items in found.values() for item in items}) == 1


@pytest.mark.parametrize(
    ("ref", "repo", "code"),
    [
        ("", "pirlruc/containerdevops", 0),
        ("", "pirlruc/caller", 1),
        ("a" * 40, "pirlruc/caller", 0),
        ("a" * 39, "pirlruc/caller", 1),
        ("6.26.0", "pirlruc/caller", 0),
        ("main", "pirlruc/caller", 1),
        ("feature-x", "pirlruc/containerdevops", 1),
    ],
)
def test_the_guard_refuses_a_branch(stub_docker: Path, ref: str, repo: str, code: int) -> None:
    """Only a full commit SHA or a tag of this repository passes."""
    gh = stub_docker / "bin" / "gh"
    gh.write_text('#!/bin/sh\ncase "$*" in *git/ref/tags/6.26.0) exit 0 ;; esac\nexit 1\n')
    gh.chmod(0o755)
    script = guards()["container-scan.yml"][0]
    assert run_step(stub_docker, script, SCRIPTS_REF=ref, REPO=repo, JOB=JOB)[0] == code


@pytest.mark.parametrize("ref", ["../heads/main", "6.26.0/../../heads/main", "6.26.0-x", "v6", "A" * 40])
def test_the_guard_checks_the_form_before_it_asks(stub_docker: Path, ref: str) -> None:
    """The ref is part of an API path, and ``..`` walks to a branch."""
    gh = stub_docker / "bin" / "gh"
    gh.write_text('#!/bin/sh\necho "$*" >> "$LOG"\nexit 0\n')
    gh.chmod(0o755)
    script = guards()["container-scan.yml"][0]
    code, output = run_step(stub_docker, script, SCRIPTS_REF=ref, REPO="pirlruc/caller", JOB=JOB)
    assert code == 1, output
    assert (stub_docker / "log").read_text() == ""


@pytest.mark.parametrize(("repo", "code"), [("NjordLabs/containerdevops", 0), ("pirlruc/containerdevops", 1)])
def test_the_guard_reads_its_own_repository_from_the_job(stub_docker: Path, repo: str, code: int) -> None:
    """The guard keeps working after a transfer, and the old name is then a caller."""
    job = JOB.replace("pirlruc/", "NjordLabs/")
    script = guards()["container-scan.yml"][0]
    assert run_step(stub_docker, script, SCRIPTS_REF="", REPO=repo, JOB=job)[0] == code


def test_no_step_compares_with_a_literal_repository() -> None:
    """An owner in a condition is wrong after a transfer (CI-034)."""
    for path in sorted(WORKFLOWS.glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(github\.repository|\$\{REPO\}\"?) *[=!]= *['\"]?pirlruc/", text), path.name
