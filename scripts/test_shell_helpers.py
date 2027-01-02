"""Run the shell helpers with a stub docker that records its arguments."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

SCRIPTS = Path(__file__).resolve().parent
STUB = """#!/bin/sh
echo "$*" >> "$LOG"
case "$*" in
*"up --wait"*) exit "${UP_RC:-0}" ;;
*"ps --all --quiet"*) echo c1 ;;
"inspect c1") printf '[{"Config":{"Labels":{"com.docker.compose.service":"app"}},"State":{"Status":"%s","ExitCode":1}}]' "${STATE:-running}" ;;
*"config --format json"*) if [ -n "${COMPOSE_JSON:-}" ]; then cat "$COMPOSE_JSON"; else echo '{"services":{"app":{}}}'; fi ;;
*"imagetools inspect"*) printf '%s\\n' "${TAG_DIGEST:-}" ;;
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
    code, log = run(work, "bash", script, COMPOSE_FILES="compose.yml", UP_RC="1", STATE="exited")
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


def test_smoke_accepts_a_stack_that_is_in_order(work: Path) -> None:
    """``up --wait`` returns 1 for a one-shot service that has ended."""
    code, log = run(work, "bash", str(SCRIPTS / "compose-smoke.sh"), COMPOSE_FILES="compose.yml", UP_RC="1")
    assert code == 0
    assert log.count("down --remove-orphans") == 1


def test_smoke_runs_http_checks_for_one_stack_only(work: Path) -> None:
    """The list does not say which of two stacks it is for."""
    script = str(SCRIPTS / "compose-smoke.sh")
    env = {"HTTP_CHECKS": "not a check"}
    assert run(work, "bash", script, COMPOSE_STACKS="# x\ncompose.yml\n", **env)[0] == 1
    code, log = run(work, "bash", script, COMPOSE_STACKS="compose.yml\ncompose.yml\n", **env)
    assert (code, "up --wait" in log) == (2, False)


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


def test_dockle_exemptions_come_from_the_caller(work: Path) -> None:
    """An exemption of one image does not apply to every caller."""
    script = str(SCRIPTS / "dockle-image.sh")
    assert "--ignore" not in run(work, "sh", script, "a:1")[1]
    _, log = run(work, "sh", script, "a:1", DOCKLE_IGNORE="DKL-LI-0002 X", DOCKLE_ACCEPT_FILES="settings.py")
    assert "--ignore DKL-LI-0002 --ignore X --accept-file settings.py" in log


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


GOOD_SERVICE = {
    "image": f"a:1@sha256:{'0' * 64}",
    "restart": "unless-stopped",
    "healthcheck": {"test": ["CMD", "true"]},
    "mem_limit": "67108864",
    "pids_limit": 100,
    "ports": [{"target": 80, "published": "80", "host_ip": "127.0.0.1"}],
}
ONE_SHOT = {"image": GOOD_SERVICE["image"], "restart": "no", "mem_limit": "67108864"}
SWARM_LIMITS = {
    "restart": None,
    "pids_limit": None,
    "deploy": {"restart_policy": {"condition": "any"}, "resources": {"limits": {"pids": 5}}},
}


def compose_gates(work: Path, service: dict[str, object]) -> tuple[int, str, str]:
    """Run the gates on one resolved service and return the code, stderr, and docker calls."""
    resolved = work / "resolved.json"
    resolved.write_text(json.dumps({"services": {"app": service}}))
    log = work / "log"
    log.write_text("")
    env = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(log), "HOME": str(work)}
    result = subprocess.run(
        ["bash", str(SCRIPTS / "check-compose-gates.sh"), "compose.yml"],
        cwd=work,
        env={**env, "COMPOSE_JSON": str(resolved)},
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stderr, log.read_text()


@pytest.mark.parametrize("change", [{}, SWARM_LIMITS], ids=["compose", "swarm"])
def test_compose_gates_accept_a_complete_service(work: Path, change: dict[str, object]) -> None:
    """Both ways to set a limit count, and profiles are resolved."""
    code, errors, log = compose_gates(work, {**GOOD_SERVICE, **change})
    assert (code, errors) == (0, "")
    assert "--profile * " in log


def test_compose_gates_accept_a_one_shot_service(work: Path) -> None:
    """A one-shot service ends, so it has no health check (DOCKER-COMPOSE-002)."""
    assert compose_gates(work, ONE_SHOT)[:2] == (0, "")


@pytest.mark.parametrize(
    ("rule", "change"),
    [
        ("001", {"image": "a:1"}),
        ("002", {"healthcheck": None}),
        ("002", {"healthcheck": {"disable": True}}),
        ("002", {"healthcheck": {"test": ["NONE"]}}),
        ("002", {"restart": None}),
        ("005", {"privileged": True}),
        ("006", {"ports": [{"target": 80, "published": "80"}]}),
        ("006", {"ports": [{"target": 80}]}),
        ("007", {"mem_limit": None}),
        ("007", {"pids_limit": None}),
        ("007", {"pids_limit": -1}),
    ],
)
def test_compose_gates_reject(work: Path, rule: str, change: dict[str, object]) -> None:
    """Each broken rule fails and is the only rule that is named."""
    code, errors, _ = compose_gates(work, {**GOOD_SERVICE, **change})
    assert code == 1
    assert errors.count("DOCKER-COMPOSE-") == 1
    assert f"DOCKER-COMPOSE-{rule}" in errors


def scanner_stub(work: Path, name: str) -> None:
    """Record the arguments of a scanner and the size of an ignore file or config."""
    stub = work / "bin" / name
    stub.write_text(
        f'#!/bin/sh\necho "{name} $*" >> "$LOG"\n'
        'while [ $# -gt 0 ]; do case "$1" in --ignorefile|--config)\n'
        'echo "$1 bytes=$(wc -c < "$2")" >> "$LOG" ;; esac; shift; done\n'
    )
    stub.chmod(0o755)


@pytest.mark.parametrize(
    ("name", "flag", "ignore"),
    [("trivy", "--ignorefile", ".trivyignore"), ("grype", "--config", ".grype.yaml")],
)
def test_ignorefile_none_overrides_the_files_a_scanner_finds(
    work: Path, name: str, flag: str, ignore: str
) -> None:
    """Both scanners load their ignore file from the working directory without a flag."""
    scanner_stub(work, name)
    (work / ignore).write_text("CVE-2020-0001\n")
    env = {"IMAGE": "a:1", "SEV": "high", "IGNOREFILE": "none"}
    code, log = run(work, "bash", str(SCRIPTS / "scan-image.sh"), name, **env)
    assert code == 0
    assert f"{flag} bytes=0" in log
    assert ignore not in log


def tag_digest(work: Path, tags: str, digest: str) -> subprocess.CompletedProcess[str]:
    """Resolve published tags with the docker stub."""
    env = {"PATH": f"{work / 'bin'}:{os.environ['PATH']}", "LOG": str(work / "log")}
    return subprocess.run(
        ["bash", str(SCRIPTS / "published-digest.sh"), "ghcr.io/o/i"],
        env={**env, "TAGS": tags, "TAG_DIGEST": digest},
        capture_output=True,
        text=True,
        check=False,
    )


def test_published_digest_reads_every_tag_of_the_signed_package(work: Path) -> None:
    """Docker Hub copies are not signed, so their tags are left out."""
    digest = f"sha256:{'1' * 64}"
    result = tag_digest(work, "ghcr.io/o/i:1\nghcr.io/o/i:latest\no/i:1\n", digest)
    assert (result.returncode, result.stdout) == (0, f"{digest}\n")
    assert (work / "log").read_text().count("imagetools inspect ghcr.io/o/i:") == 2
    assert "inspect o/i" not in (work / "log").read_text()


@pytest.mark.parametrize(("tags", "digest"), [("o/i:1", f"sha256:{'1' * 64}"), ("ghcr.io/o/i:1", "")])
def test_published_digest_fails_without_a_digest(work: Path, tags: str, digest: str) -> None:
    """Nothing to sign is an error, not a pass (CI-035)."""
    assert tag_digest(work, tags, digest).returncode == 1


@pytest.mark.parametrize(("failures", "code", "pushes"), [(0, 0, 1), (2, 0, 3), (3, 1, 3)])
def test_a_push_is_retried_a_bounded_number_of_times(work: Path, failures: int, code: int, pushes: int) -> None:
    """A registry error passes on the third attempt, and a persistent one fails (CI-035)."""
    (work / "bin" / "docker").write_text(
        f'#!/bin/sh\necho "$*" >> "$LOG"\n[ "$(wc -l < "$LOG")" -gt {failures} ]\n'
    )
    result, log = run(work, "sh", str(SCRIPTS / "push-with-retry.sh"), "ghcr.io/x/y:z", PUSH_WAITS="0 0")
    assert (result, log.splitlines()) == (code, ["push ghcr.io/x/y:z"] * pushes)


LOCAL_STUB = """#!/bin/sh
echo "$*" >> "$LOG"
share=""
for arg in "$@"; do
	case "${arg}" in *:/work | *:/work:ro) share="${arg%%:/work*}" ;; esac
done
case "$*" in
*dive-report.json*) printf '{"image":{"efficiencyScore":1}}' > "${share}/dive-report.json" ;;
*goodwithtech/dockle*) printf '{"details":%s}' "${DOCKLE_DETAILS:-[]}" ;;
*container-structure-test*) cat "${share}/structure-test.yml" >> "$LOG" ;;
create*) echo c1 ;;
export*) tar -cf - -T /dev/null ;;
esac
exit 0
"""


def local_check(work: Path, *options: str, **env: str) -> tuple[int, str]:
    """Run check-container-local.sh with stubs only, and a config outside the repository."""
    (work / "bin" / "docker").write_text(LOCAL_STUB)
    (work / "config.yml").write_text("outside: true\n")
    path = f"{work / 'bin'}:/usr/bin:/bin"
    command = ("bash", str(SCRIPTS / "check-container-local.sh"), "--image", "x:1", "--skip-age")
    dockerfile = ("--dockerfile", str(SCRIPTS.parent / "docker" / "ci-container" / "Dockerfile"))
    return run(work, *command, *dockerfile, *options, PATH=path, XDG_CACHE_HOME=str(work / "cache"), **env)


def test_the_local_check_hands_over_a_config_outside_the_repository(work: Path) -> None:
    """Docker Desktop cannot mount every folder, so the config is copied to the cache folder."""
    code, log = local_check(work, "--structure-test", str(work / "config.yml"), "--skip-scan")
    assert code == 0, log
    assert "outside: true" in log
    assert not list((work / "cache" / "containerdevops-local").glob("share.*"))


def test_the_local_check_fails_on_a_fatal_dockle_finding(work: Path) -> None:
    """The build job blocks on dockle, so the local check does too (CI-008)."""
    fatal = '[{"code":"CIS-DI-0009","level":"FATAL","title":"t","alerts":["a"]}]'
    assert local_check(work, "--skip-scan")[0] == 0
    assert local_check(work, "--skip-scan", DOCKLE_DETAILS=fatal)[0] == 1
    assert local_check(work, "--skip-scan", "--advisory", DOCKLE_DETAILS=fatal)[0] == 0


@pytest.mark.parametrize("options", ["", "--network host --dns 1.1.1.1"])
def test_the_local_trivy_container_keeps_its_database(work: Path, options: str) -> None:
    """The options reach the Trivy container only, and the database is in a volume."""
    (work / "bin" / "curl").write_text("#!/bin/sh\nexit 1\n")
    (work / "bin" / "curl").chmod(0o755)
    log = local_check(work, CONTAINER_LOCAL_TRIVY_DOCKER_ARGS=options)[1]
    trivy = next(line for line in log.splitlines() if "aquasec/trivy" in line)
    assert "-v containerdevops-local-trivy:/root/.cache/trivy" in trivy
    assert (f" {options} aquasec/trivy" in trivy) if options else ("--network" not in trivy)
    assert not any("--network" in line for line in log.splitlines() if line != trivy)


@pytest.mark.parametrize("limit", ["300.5", "0", "-1", "300MB", "a[0]"])
def test_a_size_limit_is_a_whole_number(work: Path, limit: str) -> None:
    """Bash arithmetic fails on 300.5 inside ``if``, which then passes the gate (CI-035)."""
    code, log = run(work, "bash", str(SCRIPTS / "check-image-size.sh"), "a:1", limit)
    assert (code, log) == (2, "")


@pytest.mark.parametrize(
    "change",
    [
        {"restart": None, "deploy": {"restart_policy": {"condition": "none"}}},
        {"restart": "unless-stopped", "deploy": {"restart_policy": {"condition": "none"}}},
    ],
    ids=["policy", "policy over restart"],
)
def test_compose_gates_accept_a_one_shot_restart_policy(work: Path, change: dict[str, object]) -> None:
    """``restart_policy`` none is the same as restart no, and it wins over ``restart``."""
    assert compose_gates(work, {**ONE_SHOT, **change})[:2] == (0, "")


def test_compose_gates_hold_a_restarting_policy_to_the_health_check(work: Path) -> None:
    """A policy that restarts makes a long-running service, whatever ``restart`` says."""
    change = {"restart": "no", "pids_limit": 5, "deploy": {"restart_policy": {"condition": "any"}}}
    code, errors, _ = compose_gates(work, {**ONE_SHOT, **change})
    assert code == 1
    assert "no active healthcheck" in errors


def threshold(work: Path, line: str) -> tuple[int, str]:
    """Read the key ``k`` from a profile that holds one line."""
    (work / "profile.yml").write_text(line + "\n")
    command = ["bash", str(SCRIPTS / "read-thresholds.sh"), "k", "profile.yml"]
    result = subprocess.run(command, cwd=work, capture_output=True, text=True, check=False)
    return result.returncode, result.stdout


@pytest.mark.parametrize(
    ("line", "value"),
    [
        ("k: 5", "5"),
        ("k: high # why", "high"),
        ("k:5", "5"),
        ('k: "a # b" # why', "a # b"),
        ("k: 'a b'", "a b"),
        ("k: a#b\r", "a#b"),
    ],
)
def test_read_thresholds_reads_the_value(work: Path, line: str, value: str) -> None:
    """The value is the whole scalar, without its comment and quotes."""
    assert threshold(work, line) == (0, f"{value}\n")


@pytest.mark.parametrize("line", ["k:", "k: # no value", "k:   ", 'k: ""', 'k: "open', "other: 1"])
def test_read_thresholds_fails_without_a_value(work: Path, line: str) -> None:
    """A comment is not a value (CI-022)."""
    assert threshold(work, line) == (1, "")


@pytest.mark.parametrize(
    ("image", "key"),
    [
        ("ghcr.io/o/i@sha256:1", "ghcr.io"),
        ("localhost:5000/i:1", "localhost:5000"),
        ("localhost/i", "localhost"),
        ("owner/app@sha256:1", "https://index.docker.io/v1/"),
        ("nginx:1.27", "https://index.docker.io/v1/"),
        ("docker.io/library/nginx", "https://index.docker.io/v1/"),
        ("index.docker.io/owner/app", "https://index.docker.io/v1/"),
        ("registry-1.docker.io/owner/app", "https://index.docker.io/v1/"),
    ],
)
def test_the_token_is_stored_for_the_registry_of_the_image(work: Path, image: str, key: str) -> None:
    """The first part of ``owner/app`` is not a registry."""
    script = str(SCRIPTS / "verify-image-signature.sh")
    code, _ = run(work, "sh", script, image, "^x", "signature", REGISTRY_TOKEN="not-a-real-token")
    assert code == 0
    assert list(json.loads((work / "log.config").read_text())["auths"]) == [key]


@pytest.mark.parametrize(
    ("env", "types"),
    [({}, "os,library"), ({"CONTAINER_LOCAL_PKG_TYPES": "library"}, "library")],
    ids=["default", "narrowed"],
)
def test_the_local_check_scans_the_types_of_the_build_job(work: Path, env: dict[str, str], types: str) -> None:
    """A vulnerable system package passed the local check and failed in CI (CI-022)."""
    (work / "bin" / "curl").write_text("#!/bin/sh\nexit 1\n")
    (work / "bin" / "curl").chmod(0o755)
    trivy = next(line for line in local_check(work, **env)[1].splitlines() if "aquasec/trivy" in line)
    assert f"--pkg-types {types} " in trivy
    text = (SCRIPTS / "check-container-local.sh").read_text()
    assert 'PKG_TYPES="${PKG_TYPES_LOCAL}"' in text
    assert "--pkg-types library" not in text
    build = (SCRIPTS.parent / ".github" / "workflows" / "container-build.yml").read_text()
    assert "default: os,library" in build or 'default: "os,library"' in build


FATAL_REPORT = '{"details":[{"code":"CIS-DI-0009","level":"FATAL","title":"t","alerts":["a"]}]}'


def dockle(work: Path, stub: str, **env: str) -> int:
    """Run dockle-image.sh with a docker stub of its own."""
    (work / "bin" / "docker").write_text(f"#!/bin/sh\n{stub}\n")
    return run(work, "sh", str(SCRIPTS / "dockle-image.sh"), "a:1", **env)[0]


@pytest.mark.parametrize(("env", "path"), [({}, "scan-results/dockle.json"), ({"DOCKLE_REPORT": "x/y.json"}, "x/y.json")])
def test_dockle_keeps_its_report(work: Path, env: dict[str, str], path: str) -> None:
    """An artifact carries it to DefectDojo, also when the gate fails."""
    assert dockle(work, f"echo '{FATAL_REPORT}'", **env) == 1
    assert json.loads((work / path).read_text())["details"][0]["code"] == "CIS-DI-0009"


def test_a_failed_dockle_scan_leaves_no_report(work: Path) -> None:
    """An old or partial file would be uploaded as the result of this image."""
    (work / "scan-results").mkdir()
    (work / "scan-results" / "dockle.json").write_text("{}")
    assert dockle(work, "echo 'cannot pull'; exit 1") == 1
    assert not (work / "scan-results" / "dockle.json").exists()


def test_the_published_rescan_uploads_the_dockle_report() -> None:
    """The artifact name starts as the other results of the image do."""
    text = (SCRIPTS.parent / ".github" / "workflows" / "container-published-rescan.yml").read_text()
    steps = yaml.safe_load(text)["jobs"]["dockle"]["steps"]
    upload = next(step for step in steps if "upload-artifact" in step.get("uses", ""))
    assert upload["with"]["name"] == "${{ inputs.results_artifact }}-dockle"
    assert upload["with"]["path"] == "scan-results/dockle.json"
    assert upload["if"] == "always()"
