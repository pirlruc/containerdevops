#!/usr/bin/env python3
"""List, and on request delete, old handoff versions of a GHCR package (CDO-SWEEP-001).

An image pipeline hands an image between jobs under a ``ci-run-*`` tag, and
``container-handoff-cleanup`` removes the version of its own run. A version stays
when that job did not run. This sweep finds such versions:

- A candidate has at least one tag, every tag starts with ``ci-run-``, and it was
  last updated more than ``--days`` days ago. An untagged version is never a
  candidate: it can be a platform manifest of a published index.
- Every other tagged version is read as an index, except a signature version
  whose tags all start with ``sha256-``. A candidate that one of them references
  stays.
- Any list or read error stops the sweep before the first deletion (CI-035).

Without ``--delete`` the candidates are listed and nothing is deleted.

Usage:
    registry_sweep.py --owner me --package app --days 14 [--delete]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.parse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

HANDOFF = "ci-run-"
SIGNATURE = "sha256-"
Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class SweepError(RuntimeError):
    """The registry could not be read, so nothing may be deleted."""


@dataclass(frozen=True)
class Version:
    """One package version as the GitHub API lists it."""

    id: int
    digest: str
    tags: tuple[str, ...]
    updated: datetime

    def is_handoff(self) -> bool:
        """Return whether every tag of a tagged version is a handoff tag."""
        return bool(self.tags) and all(tag.startswith(HANDOFF) for tag in self.tags)

    def is_index_to_read(self) -> bool:
        """Return whether the version can reference a handoff manifest."""
        return bool(self.tags) and not self.is_handoff() and not all(tag.startswith(SIGNATURE) for tag in self.tags)


@dataclass(frozen=True)
class Package:
    """Where the package lives and how its manifests are read."""

    owner: str
    name: str
    registry: str = "ghcr.io"

    def api(self) -> str:
        """Return the API path of the versions of the package."""
        return f"/users/{self.owner}/packages/container/{urllib.parse.quote(self.name, safe='')}/versions"

    def ref(self, digest: str) -> str:
        """Return the registry reference of one digest.

        Args:
            digest: Manifest digest, ``sha256:…``.
        """
        return f"{self.registry}/{self.owner}/{self.name}@{digest}"


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a command and capture its text output."""
    return subprocess.run(command, capture_output=True, text=True, check=False)


def _checked(run: Runner, command: list[str], what: str) -> str:
    """Return the output of a command, or raise SweepError with its error.

    Args:
        run: Runs a command and returns its result.
        command: The command.
        what: What the command reads, for the message.
    """
    result = run(command)
    if result.returncode != 0:
        raise SweepError(f"cannot read {what}: {(result.stderr or result.stdout).strip()}")
    return result.stdout


def parse_versions(text: str) -> list[Version]:
    """Return the versions of the slurped pages of the versions API.

    Args:
        text: JSON of ``gh api --paginate --slurp``.
    """
    try:
        pages = json.loads(text)
        return [
            Version(
                id=int(item["id"]),
                digest=str(item["name"]),
                tags=tuple(item["metadata"]["container"]["tags"]),
                updated=datetime.fromisoformat(item["updated_at"]),
            )
            for page in pages
            for item in page
        ]
    except (ValueError, KeyError, TypeError) as exc:
        raise SweepError(f"the version list has an unexpected form: {exc!r}") from exc


def list_versions(package: Package, run: Runner) -> list[Version]:
    """Return every version of the package. An empty list is an error.

    Args:
        package: The package.
        run: Runs a command and returns its result.
    """
    text = _checked(run, ["gh", "api", "--paginate", "--slurp", package.api()], f"the versions of {package.name}")
    versions = parse_versions(text)
    if not versions:
        raise SweepError(f"{package.name} lists no version, so nothing was checked")
    return versions


def referenced(package: Package, versions: Sequence[Version], run: Runner) -> set[str]:
    """Return every digest that a tagged index of the package references.

    Args:
        package: The package.
        versions: Every version of the package.
        run: Runs a command and returns its result.
    """
    needed: set[str] = set()
    for version in versions:
        if not version.is_index_to_read():
            continue
        what = f"{version.digest} ({','.join(version.tags)})"
        raw = _checked(run, ["docker", "buildx", "imagetools", "inspect", "--raw", package.ref(version.digest)], what)
        try:
            manifests = json.loads(raw).get("manifests") or []
        except (ValueError, AttributeError) as exc:
            raise SweepError(f"{what} is not a manifest: {exc!r}") from exc
        needed.update(str(item.get("digest", "")) for item in manifests)
    return needed


def plan(versions: Sequence[Version], needed: set[str], cutoff: datetime) -> tuple[list[Version], list[Version]]:
    """Split the old handoff versions into those to delete and those that stay.

    Args:
        versions: Every version of the package.
        needed: Digests that a tagged index references.
        cutoff: Versions updated after this time are not old.
    """
    old = [version for version in versions if version.is_handoff() and version.updated < cutoff]
    return [v for v in old if v.digest not in needed], [v for v in old if v.digest in needed]


def sweep(package: Package, days: int, delete: bool, run: Runner, now: datetime) -> list[str]:
    """Read the package, then list or delete its unneeded old handoff versions.

    Args:
        package: The package.
        days: Age in days after which a handoff version is old.
        delete: Delete the candidates. Without it nothing is deleted.
        run: Runs a command and returns its result.
        now: The current time.

    Returns:
        One line per version that could not be deleted.
    """
    versions = list_versions(package, run)
    gone, stay = plan(versions, referenced(package, versions, run), now - timedelta(days=days))
    for version in stay:
        print(f"::warning::version {version.id} ({','.join(version.tags)}) stays: a tagged index references it")
    verb = "deleting" if delete else "would delete"
    failed = []
    for version in gone:
        print(f"{verb} version {version.id} ({','.join(version.tags)}, updated {version.updated:%Y-%m-%d})")
        if delete and run(["gh", "api", "-X", "DELETE", f"{package.api()}/{version.id}"]).returncode != 0:
            failed.append(f"version {version.id} could not be deleted")
    print(f"{len(gone)} of {len(versions)} versions of {package.name} are old handoffs that nothing references")
    return failed


def main(argv: Sequence[str] | None = None, run: Runner = _run, now: datetime | None = None) -> int:
    """Run the sweep and print one error line per problem.

    Args:
        argv: Command-line arguments without the program name.
        run: Runs a command and returns its result.
        now: The current time. The default is the clock.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--owner", required=True)
    parser.add_argument("--package", required=True)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--registry", default="ghcr.io")
    parser.add_argument("--delete", action="store_true")
    args = parser.parse_args(argv)
    if args.days < 1:
        print("::error::--days must be 1 or more")
        return 1
    package = Package(args.owner, args.package, args.registry)
    try:
        failed = sweep(package, args.days, args.delete, run, now or datetime.now(UTC))
    except SweepError as exc:
        print(f"::error::{exc}. Nothing was deleted (CI-035)")
        return 1
    for line in failed:
        print(f"::error::{line}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
