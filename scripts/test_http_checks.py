"""Header and proxy faults fail the smoke test and are named (CDO-HEADERS-001)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import http_checks as hc
import pytest


class Handler(BaseHTTPRequestHandler):
    """A proxy that drops the inherited header for one path."""

    def do_GET(self) -> None:
        """Answer by path."""
        self.send_response({"/moved": 301, "/none": 404}.get(self.path, 200))
        self.send_header("Content-Type", "text/html; charset=utf-8")
        if self.path == "/moved":
            self.send_header("Location", "/")
        if self.path != "/nested":
            self.send_header("X-Frame-Options", "DENY")
        self.end_headers()

    def log_message(self, *_args: object) -> None:
        """Stay quiet."""


@pytest.fixture(scope="module")
def site() -> Iterator[str]:
    """A local server on a free port."""
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("/ | 200 | content-type: text/html | X-Frame-Options: DENY", ""),
        ("/ | 200 | x-frame-options:", ""),
        ("/moved | 301 | location: /", ""),
        ("/none | 404", ""),
        ("/none | 200", "status 404, expected 200"),
        ("/nested | 200 | X-Frame-Options: DENY", "/nested: header X-Frame-Options is missing"),
        ("/ | 200 | Content-Type: json", "expected 'json'"),
    ],
)
def test_one_check(
    site: str, line: str, problem: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The status is exact, and a header must contain the text."""
    monkeypatch.setenv("HTTP_CHECKS", f"# comment\n\n{site}{line}\n")
    assert hc.main() == (1 if problem else 0)
    assert problem in capsys.readouterr().err


@pytest.mark.parametrize("text", ["", "# only", "/path | 200", "http://x", "http://x | ok", "http://x | 200 | noheader"])
def test_a_list_that_cannot_be_read_is_an_error(text: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty list is not a pass (CI-035)."""
    monkeypatch.setenv("HTTP_CHECKS", text)
    assert hc.main() == 2


def test_no_answer_is_a_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    """The connection is tried again before that."""
    waits: list[float] = []
    monkeypatch.setattr(hc, "pause", waits.append)
    found = hc.problems(hc.Check("http://127.0.0.1:9/", 200, ()))
    assert "no answer" in found[0]
    assert len(waits) == 9
