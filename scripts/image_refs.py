#!/usr/bin/env python3
"""Read the image references of a Dockerfile.

``final-base`` prints the registry image under the final stage. A stage alias is
followed to its own base, ``--platform`` and other flags are skipped, and an
``ARG`` in the reference is replaced. BUILD_ARGS holds newline-separated
``KEY=value`` pairs that replace the defaults, as ``docker build`` does. A final
stage on ``scratch`` has no base, and nothing is printed.
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

VAR_RE = re.compile(
    r"\$(?:(?P<plain>[A-Za-z_]\w*)|\{(?P<name>[A-Za-z_]\w*)(?:(?P<op>:?[-+])(?P<word>[^}]*))?\})"
)
ARG_RE = re.compile(r"(?i)^ARG\s+(.*)$")
FROM_RE = re.compile(r"(?i)^FROM\s+(.*)$")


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
    """Return the defaults of the ARG lines before the first FROM."""
    values: dict[str, str] = {}
    for line in lines:
        if FROM_RE.match(line):
            break
        found = ARG_RE.match(line)
        for item in found.group(1).split() if found else []:
            name, _, value = item.partition("=")
            values[name] = value.strip("\"'")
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


def main(argv: list[str]) -> int:
    """Print the final base of one Dockerfile."""
    if len(argv) != 2 or argv[0] != "final-base":
        print("usage: image_refs.py final-base DOCKERFILE", file=sys.stderr)
        return 2
    try:
        base = final_base(Path(argv[1]).read_text(encoding="utf-8"), os.environ.get("BUILD_ARGS", ""))
    except (OSError, ValueError) as error:
        print(f"error: {argv[1]}: {error}", file=sys.stderr)
        return 1
    if base:
        print(base)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
