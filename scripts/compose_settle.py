#!/usr/bin/env python3
"""Decide whether a Compose project came up, after ``docker compose up --wait``.

``--wait`` alone gives a wrong answer for a one-shot service. It fails when the
service ends with 0 before the others are ready, and it passes when the service
fails after the others are ready.

A one-shot service has ``restart: "no"``, or another service waits for it with
``service_completed_successfully``. It must end with 0. Every other service must
run, and be healthy when it has a health check. A one-shot that still runs at the
time limit is accepted and named.

Usage: compose_settle.py SECONDS [docker compose options]
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from typing import Any

LABEL = "com.docker.compose.service"
pause = time.sleep


def docker(*args: str) -> str:
    """Return the output of a docker command."""
    return subprocess.run(["docker", *args], capture_output=True, text=True, check=True).stdout


def services(config: dict[str, Any]) -> tuple[set[str], set[str]]:
    """Return the services that must have a container, and the one-shot ones."""
    items: dict[str, dict[str, Any]] = config.get("services") or {}
    wanted = {name for name, item in items.items() if _replicas(item) != 0}
    one_shot = {name for name, item in items.items() if item.get("restart") == "no"}
    for item in items.values():
        needs = item.get("depends_on") or {}
        one_shot |= {
            name for name, need in needs.items() if need.get("condition") == "service_completed_successfully"
        }
    return wanted, one_shot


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


def wrong(wanted: set[str], found: list[tuple[str, str, str]]) -> list[str]:
    """Return the services without a container, and the containers in a wrong state."""
    missing = wanted - {name for name, _, _ in found}
    problems = [f"{name} has no container" for name in sorted(missing)]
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
