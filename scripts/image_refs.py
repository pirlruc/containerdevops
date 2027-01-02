#!/usr/bin/env python3
"""Read the image references of Dockerfiles and Compose files.

``list`` prints every registry image of the Compose files and Dockerfiles, one
per line and each one once. Compose services of every profile count. A service
that only has ``build`` has no registry image: name its Dockerfile. An image
without a digest fails (DOCKER-COMPOSE-001, DOCKER-BUILD-003). In a Dockerfile,
``FROM``, ``COPY --from``, and ``RUN --mount=from`` count.

``contexts`` checks BUILD_CONTEXTS, the named build contexts of a build. An image
needs a digest, and a remote Git repository needs a commit.

``final-base`` prints the registry image under the final stage. A stage alias is
followed to its own base, ``--platform`` and other flags are skipped, and an
``ARG`` in the reference is replaced. BUILD_ARGS holds newline-separated
``KEY=value`` pairs that replace the defaults, as ``docker build`` does; ``list``
reads it too. A final
stage on ``scratch`` has no base, and nothing is printed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

VAR_RE = re.compile(r"\$(?:(?P<plain>[A-Za-z_]\w*)|\{(?P<name>[A-Za-z_]\w*)(?:(?P<op>:?[-+])(?P<word>[^}]*))?\})")
ARG_RE = re.compile(r"(?i)^ARG\s+(.*)$")
FROM_RE = re.compile(r"(?i)^FROM\s+(.*)$")
COPY_RE = re.compile(r"(?i)^(?:ONBUILD\s+)?(?:COPY|RUN)\s+((?:--\S+\s+)+)")
SOURCE_RE = re.compile(r"--from=(\S+)|--mount=(?:\S*,)?from=([^,\s]+)")


@dataclass(frozen=True)
class Stage:
    """One FROM line, before the arguments are replaced."""

    ref: str
    alias: str


def instructions(text: str) -> list[str]:
    """Return the logical lines, without comments and with continuations joined."""
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    joined = re.sub(r"\\[ \t]*\n", " ", "\n".join(lines))
    return [line.strip() for line in joined.splitlines() if line.strip()]


def pairs(text: str) -> dict[str, str]:
    """Return ``KEY=value`` lines as a mapping."""
    lines = [line.strip() for line in text.splitlines()]
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def global_args(lines: list[str]) -> dict[str, str]:
    """Return the defaults of the ARG lines before the first FROM. A quoted default is one value."""
    values: dict[str, str] = {}
    for line in lines:
        if FROM_RE.match(line):
            break
        found = ARG_RE.match(line)
        for item in shlex.split(found.group(1)) if found else []:
            name, _, value = item.partition("=")
            values[name] = value
    return values


def stages(lines: list[str]) -> list[Stage]:
    """Return every FROM line in order."""
    found: list[Stage] = []
    for line in lines:
        match = FROM_RE.match(line)
        if match:
            words = [word for word in match.group(1).split() if not word.startswith("--")]
            alias = words[2] if len(words) > 2 and words[1].lower() == "as" else ""
            found.append(Stage(words[0], alias.lower()))
    return found


def _replace(match: re.Match[str], values: dict[str, str]) -> str:
    """Return the value of one variable. An empty result without a default is an error."""
    name = match.group("plain") or match.group("name")
    value = values.get(name, "")
    operator, word = match.group("op") or "", match.group("word") or ""
    if operator.endswith("+"):
        return word if value else ""
    if not value and not word:
        raise ValueError(f"{match.group(0)} has no ARG default and no build argument")
    return value or word


def resolve(ref: str, values: dict[str, str]) -> str:
    """Replace the variables of a reference."""
    result = VAR_RE.sub(lambda match: _replace(match, values), ref)
    if "$" in result:
        raise ValueError(f"{ref} resolves to another substitution: {result}")
    return result


def final_base(text: str, build_args: str = "") -> str:
    """Return the registry image under the final stage, or an empty string for scratch."""
    lines = instructions(text)
    found = stages(lines)
    if not found:
        raise ValueError("no FROM line")
    values = {**global_args(lines), **pairs(build_args)}
    aliases: dict[str, str] = {}
    base = ""
    for stage in found:
        ref = resolve(stage.ref, values)
        base = aliases.get(ref.lower(), ref)
        if stage.alias:
            aliases[stage.alias] = base
    return "" if base == "scratch" else base


def copied(line: str) -> list[str]:
    """Return what the flags of a COPY or RUN line read from: a stage, a number, or an image."""
    flags = COPY_RE.match(line)
    return [first or second for first, second in SOURCE_RE.findall(flags.group(1))] if flags else []


def dockerfile_images(text: str, build_args: str = "") -> list[str]:
    """Return the registry images that a build pulls. A stage and scratch are none."""
    lines = instructions(text)
    values = {**global_args(lines), **pairs(build_args)}
    seen = {"scratch"}
    images = []
    for line in lines:
        bases = stages([line])
        refs = [resolve(ref, values) for ref in [*(stage.ref for stage in bases), *copied(line)]]
        images += [ref for ref in refs if ref.lower() not in seen and not ref.isdigit()]
        seen.update(stage.alias for stage in bases)
    return images


def compose_images(entry: str) -> list[str]:
    """Return the images of a Compose file, given as ``file`` or ``file|env-file``."""
    file, _, env_file = (part.strip() for part in entry.partition("|"))
    env = ["--env-file", env_file] if env_file else []
    command = [
        "docker",
        "compose",
        *env,
        "--profile",
        "*",
        "-f",
        file,
        "config",
        "--format",
        "json",
    ]
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    if done.returncode:
        raise ValueError(f"docker compose cannot read it: {done.stderr.strip()}")
    services = json.loads(done.stdout).get("services") or {}
    return [service["image"] for service in services.values() if service.get("image") and "build" not in service]


def entries(text: str) -> list[str]:
    """Return the lines without blanks and comments."""
    lines = [line.strip() for line in text.splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def list_images(compose: str, dockerfiles: str, build_args: str = "") -> list[str]:
    """Return each image once, in order.

    Raises:
        ValueError: A file cannot be read, has an image without a digest, or no
            file has an image.
    """
    images: dict[str, None] = {}
    readers = [(entry, compose_images) for entry in entries(compose)]
    readers += [
        (entry, lambda name: dockerfile_images(Path(name).read_text(encoding="utf-8"), build_args))
        for entry in entries(dockerfiles)
    ]
    for entry, read in readers:
        try:
            found = read(entry)
        except (OSError, ValueError) as error:
            raise ValueError(f"{entry}: {error}") from error
        loose = [image for image in found if "@sha256:" not in image]
        if loose:
            raise ValueError(f"{entry}: {', '.join(loose)} has no digest")
        images |= dict.fromkeys(found)
    if not images:
        raise ValueError("no file names a registry image")
    return list(images)


def context_problems(text: str) -> list[str]:
    """Return the named build contexts that can change without a commit."""
    problems = []
    for line in entries(text):
        name, _, source = line.partition("=")
        if not source:
            problems.append(f"{line} is not name=source")
        elif source.startswith("docker-image://") and "@sha256:" not in source:
            problems.append(f"{name}: the image has no digest")
        elif re.match(r"(https?|git|ssh)://|git@", source) and not re.search(r"#[0-9a-f]{40}(:|$)", source):
            problems.append(f"{name}: a remote context needs #<commit>. Use ADD --checksum for an archive")
    return problems


def _run(options: argparse.Namespace) -> int:
    """Run one command and print its result."""
    if options.command == "contexts":
        problems = context_problems(os.environ.get("BUILD_CONTEXTS", ""))
        print(*(f"::error::{problem}" for problem in problems), sep="\n")
        return int(bool(problems))
    if options.command == "list":
        print(*list_images(options.compose, options.dockerfiles, os.environ.get("BUILD_ARGS", "")), sep="\n")
        return 0
    base = final_base(options.dockerfile.read_text(encoding="utf-8"), os.environ.get("BUILD_ARGS", ""))
    if base:
        print(base)
    return 0


def main(argv: list[str]) -> int:
    """Read the arguments and report an error on one line."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("final-base").add_argument("dockerfile", type=Path)
    commands.add_parser("contexts")
    listing = commands.add_parser("list")
    listing.add_argument("--compose", default="", help="One file, or file|env-file, per line")
    listing.add_argument("--dockerfiles", default="", help="One file per line")
    options = parser.parse_args(argv)
    try:
        return _run(options)
    except (OSError, ValueError) as error:
        print(
            f"error: {getattr(options, 'dockerfile', options.command)}: {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
