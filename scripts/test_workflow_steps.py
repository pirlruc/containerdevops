"""Steps of the reusable workflows fail when their input leaves nothing to check (CI-035)."""

from __future__ import annotations

from pathlib import Path

import pytest
from workflow_step import run_step, step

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
        ({"DOCKERHUB": "false"}, "profile toolchain needs dockerhub_image"),
        ({"PROFILE": "other"}, "profile must be toolchain or service"),
        (
            {
                "PROFILE": "service",
                "DOCKERHUB": "false",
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
        "DOCKERHUB": "true",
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
