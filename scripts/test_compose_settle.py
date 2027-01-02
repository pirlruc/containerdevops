"""The state of each service decides a smoke test, not ``up --wait`` alone.

``up --wait`` fails when a one-shot service ends with 0 first, and passes when it
fails after the other services are ready. Both were seen with Compose 5.8.
"""

from __future__ import annotations

import json
from typing import Any

import compose_settle as cs
import pytest

ONE_SHOT = {"init": {"restart": "no"}, "web": {}}


def state(status: str, code: int = 0, health: str | None = None) -> dict[str, Any]:
    """Return a container state as docker prints it."""
    return {"Status": status, "ExitCode": code, "Health": {"Status": health} if health else None}


def fake(monkeypatch: pytest.MonkeyPatch, services: dict[str, Any], *looks: dict[str, dict[str, Any]]) -> None:
    """Answer the docker commands. Each look uses the next set of states, and the last one repeats."""
    left = list(looks)

    def docker(*args: str) -> str:
        """Return the configuration, the ids, or the states."""
        if "config" in args:
            return json.dumps({"services": services})
        now = left[0]
        if "ps" in args:
            return "\n".join(now)
        if len(left) > 1:
            left.pop(0)
        return json.dumps([{"Config": {"Labels": {cs.LABEL: name}}, "State": now[name]} for name in now])

    monkeypatch.setattr(cs, "docker", docker)
    monkeypatch.setattr(cs, "pause", lambda _: None)


@pytest.mark.parametrize(
    "services",
    [
        ONE_SHOT,
        {"init": {}, "web": {"depends_on": {"init": {"condition": "service_completed_successfully"}}}},
    ],
    ids=["restart no", "dependency"],
)
def test_an_ended_one_shot_is_in_order(monkeypatch: pytest.MonkeyPatch, services: dict[str, Any]) -> None:
    """Exit code 0 is what it is for."""
    fake(monkeypatch, services, {"init": state("exited"), "web": state("running")})
    assert cs.main(["5"]) == 0


def test_a_late_failure_is_seen(monkeypatch: pytest.MonkeyPatch) -> None:
    """The one-shot still runs at the first look."""
    looks = [{"init": state("running"), "web": state("running")}, {"init": state("exited", 3), "web": state("running")}]
    fake(monkeypatch, ONE_SHOT, *looks)
    assert cs.settle([], 60) == ["init exited with 3"]


@pytest.mark.parametrize(
    ("states", "problem"),
    [
        ({"init": state("exited"), "web": state("exited")}, "web exited with 0"),
        ({"init": state("exited"), "web": state("running", health="unhealthy")}, "web is unhealthy"),
        ({"init": state("exited")}, "web has no container"),
        ({}, "init has no container"),
        ({"init": state("exited"), "web": state("created")}, "web is created and not ready after 0 s"),
        ({"init": state("exited"), "web": state("running", health="starting")}, "web is running and not ready after 0 s"),
    ],
)
def test_a_service_that_is_not_in_order_fails(
    monkeypatch: pytest.MonkeyPatch, states: dict[str, Any], problem: str
) -> None:
    """The message names the service."""
    fake(monkeypatch, ONE_SHOT, states)
    assert problem in cs.settle([], 0)


def test_a_one_shot_that_still_runs_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Some stacks use restart no for a service that stays."""
    fake(monkeypatch, ONE_SHOT, {"init": state("running"), "web": state("running", health="healthy")})
    assert cs.settle([], 0) == []
    assert "init still runs" in capsys.readouterr().out


def test_a_service_with_no_replicas_needs_no_container(monkeypatch: pytest.MonkeyPatch) -> None:
    """Zero is a valid count."""
    fake(monkeypatch, {"web": {}, "off": {"deploy": {"replicas": 0}}, "none": {"scale": 0}}, {"web": state("running")})
    assert cs.main(["0"]) == 0


def test_the_problems_are_printed(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """The exit code is 1."""
    fake(monkeypatch, {"web": {}}, {})
    assert cs.main(["0"]) == 1
    assert "error: web has no container" in capsys.readouterr().err


def test_restart_policy_none_is_one_shot(monkeypatch: pytest.MonkeyPatch) -> None:
    """The deploy form says the same as restart no."""
    stack = {"init": {"deploy": {"restart_policy": {"condition": "none"}}}, "web": {}}
    fake(monkeypatch, stack, {"init": state("exited"), "web": state("running")})
    assert cs.settle([], 0) == []


def test_restart_policy_wins_over_restart() -> None:
    """Compose applies restart_policy, so such a service stays up."""
    stack = {"web": {"restart": "no", "deploy": {"restart_policy": {"condition": "any"}}}}
    assert cs.services({"services": stack})[1] == set()


def test_every_replica_needs_a_container(monkeypatch: pytest.MonkeyPatch) -> None:
    """One container of three is not the project."""
    fake(monkeypatch, {"web": {"deploy": {"replicas": 3}}}, {"web": state("running")})
    assert cs.settle([], 0) == ["web has 1 of 3 containers"]
