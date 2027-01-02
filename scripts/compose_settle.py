#!/usr/bin/env python3
"""Decide whether a Compose project came up, after ``docker compose up --wait``.

``--wait`` alone gives a wrong answer for a one-shot service. It fails when the
service ends with 0 before the others are ready, and it passes when the service
fails after the others are ready.

A one-shot service has ``restart: "no"`` or a ``deploy.restart_policy`` with the
condition ``none``, which wins over ``restart``, or another service waits for it
with ``service_completed_successfully``. It must end with 0. Every other service
must run, and be healthy when it has a health check. Each service needs the
configured number of containers. A one-shot that still runs at the
time limit is accepted and named.

Usage: compose_settle.py SECONDS [docker compose options]
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from collections import Counter
from typing import Any

LABEL = "com.docker.compose.service"
pause = time.sleep


def docker(*args: str) -> str:
    """Return the output of a docker command."""
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=True).stdout


def services(config: dict[str, Any]) -> tuple[dict[str, int], set[str]]:
    """Return the number of containers that each service needs, and the one-shot services."""
    items: dict[str, dict[str, Any]] = config.get("services") or {}
    wanted = {name: _replicas(item) for name, item in items.items()}
    one_shot = {name for name, item in items.items() if _never_restarts(item)}
    for item in items.values():
        needs = item.get("depends_on") or {}
        one_shot |= {
            name for name, need in needs.items() if need.get("condition") == "service_completed_successfully"
        }
    return wanted, one_shot


def _never_restarts(item: dict[str, Any]) -> bool:
    """Tell whether a service ends for good, as check-compose-gates.sh reads it."""
    deploy = item.get("deploy") or {}
    mode = (deploy.get("restart_policy") or {}).get("condition") or item.get("restart")
    return mode in ("no", "none")


def _replicas(item: dict[str, Any]) -> int:
    """Return the configured number of containers."""
    deploy = item.get("deploy") or {}
    return int(item.get("scale", deploy.get("replicas", 1)))


def judge(state: dict[str, Any], one_shot: bool) -> str:
    """Return ``ok``, ``wait``, or the reason why a container is not in order."""
    status = state.get("Status", "")
    if status == "exited":
        code = state.get("ExitCode", 1)
        return "ok" if one_shot and code == 0 else f"exited with {code}"
    if status != "running":
        return "wait"
    health = (state.get("Health") or {}).get("Status", "healthy")
    if health == "unhealthy":
        return "is unhealthy"
    return "wait" if one_shot or health == "starting" else "ok"


def look(options: list[str], one_shot: set[str]) -> list[tuple[str, str, str]]:
    """Return the service, the judgement, and the status of each container."""
    ids = docker("compose", *options, "ps", "--all", "--quiet").split()
    found: list[tuple[str, str, str]] = []
    for item in json.loads(docker("inspect", *ids)) if ids else []:
        service = item["Config"]["Labels"].get(LABEL, "")
        found.append((service, judge(item["State"], service in one_shot), item["State"].get("Status", "")))
    return sorted(found)


def _short(name: str, have: int, want: int) -> str:
    """Return why a service has too few containers."""
    return f"{name} has {have} of {want} containers" if have else f"{name} has no container"


def wrong(wanted: dict[str, int], found: list[tuple[str, str, str]]) -> list[str]:
    """Return the services with too few containers, and the containers in a wrong state."""
    have = Counter(name for name, _, _ in found)
    problems = [_short(name, have[name], want) for name, want in sorted(wanted.items()) if have[name] < want]
    return problems + [f"{name} {why}" for name, why, _ in found if why not in {"ok", "wait"}]


def settle(options: list[str], seconds: float) -> list[str]:
    """Wait until every service is in order, one is not, or the time is over."""
    config = json.loads(docker("compose", *options, "config", "--format", "json"))
    wanted, one_shot = services(config)
    deadline = time.monotonic() + seconds
    while True:
        found = look(options, one_shot)
        problems = wrong(wanted, found)
        waiting = [(name, status) for name, why, status in found if why == "wait"]
        if problems or not waiting:
            return problems
        if time.monotonic() >= deadline:
            return late(waiting, one_shot, seconds)
        pause(1)


def late(waiting: list[tuple[str, str]], one_shot: set[str], seconds: float) -> list[str]:
    """Return the services that are not ready at the time limit."""
    problems: list[str] = []
    for name, status in waiting:
        if name in one_shot and status == "running":
            print(f"note: one-shot service {name} still runs after {seconds:g} s")
        else:
            problems.append(f"{name} is {status} and not ready after {seconds:g} s")
    return problems


def main(argv: list[str]) -> int:
    """Print every service that is not in order."""
    problems = settle(argv[1:], float(argv[0]))
    if problems:
        print("\n".join(f"error: {line}" for line in problems), file=sys.stderr)
        return 1
    print("every service is in order")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
