#!/usr/bin/env python3
"""Check status codes and response headers on a running stack (CDO-HEADERS-001).

HTTP_CHECKS has one check per line. Blank lines and ``#`` lines are skipped:

    URL | STATUS | Header: text | Header: text

The status must match exactly, and a redirect is not followed. Each header must
be present and contain the text. ``Header:`` without text only asks for the
header. Every line is checked on its own, because a proxy block for one path can
drop the headers that other paths have.
"""

from __future__ import annotations

import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from email.message import Message
from typing import Any

pause = time.sleep


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Return a redirect as the answer."""

    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        """Do not follow."""


@dataclass(frozen=True)
class Check:
    """One line of the list."""

    url: str
    status: int
    headers: tuple[tuple[str, str], ...]


def parse_line(line: str) -> Check:
    """Return one check, or raise ValueError with the line."""
    url, *rest = [part.strip() for part in line.split("|")]
    if not url.startswith(("http://", "https://")) or not rest or not rest[0].isdigit():
        raise ValueError(f"expected 'URL | STATUS | Header: text', got {line!r}")
    headers = [part.partition(":") for part in rest[1:]]
    if any(not name.strip() or not colon for name, colon, _ in headers):
        raise ValueError(f"expected 'Header: text' in {line!r}")
    return Check(url, int(rest[0]), tuple((name.strip(), text.strip()) for name, _, text in headers))


def parse(text: str) -> list[Check]:
    """Return the checks. A line that cannot be read is an error."""
    lines = [line.strip() for line in text.splitlines()]
    checks = [parse_line(line) for line in lines if line and not line.startswith("#")]
    if not checks:
        raise ValueError("the list of HTTP checks is empty (CI-035)")
    return checks


def _once(url: str) -> tuple[int, Message]:
    """Return the status and the headers of one request."""
    try:
        with urllib.request.build_opener(_NoRedirect).open(url, timeout=10) as answer:
            return answer.status, answer.headers
    except urllib.error.HTTPError as error:
        return error.code, error.headers


def ask(url: str, attempts: int = 10) -> tuple[int, Message]:
    """Return the answer. A refused connection is retried."""
    for _ in range(attempts - 1):
        try:
            return _once(url)
        except OSError:
            pause(1)
    return _once(url)


def problems(check: Check) -> list[str]:
    """Return what is wrong with one answer. Each line names the URL."""
    try:
        status, headers = ask(check.url)
    except OSError as error:
        return [f"{check.url}: no answer: {error}"]
    found = [] if status == check.status else [f"{check.url}: status {status}, expected {check.status}"]
    for name, text in check.headers:
        values = headers.get_all(name)
        if values is None:
            found.append(f"{check.url}: header {name} is missing")
        elif text not in ", ".join(values):
            found.append(f"{check.url}: header {name} is {', '.join(values)!r}, expected {text!r}")
    return found


def main() -> int:
    """Run every check and print every problem."""
    try:
        checks = parse(os.environ.get("HTTP_CHECKS", ""))
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    found = [line for check in checks for line in problems(check)]
    if found:
        print("\n".join(f"error: {line}" for line in found), file=sys.stderr)
        return 1
    print(f"{len(checks)} HTTP checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
