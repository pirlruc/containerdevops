"""Vendor statements hide only the packages that the vendor rebuilt (DOCKER-SEC-001)."""

from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message
from pathlib import Path
from typing import Any

import pytest
import vendor_vex as vv


def finding(cve: str, name: str, version: str) -> dict[str, Any]:
    """Return one entry of a Trivy report."""
    purl = f"pkg:deb/debian/{name}@{version}?arch=amd64"
    return {
        "VulnerabilityID": cve,
        "PkgName": name,
        "InstalledVersion": version,
        "Severity": "HIGH",
        "PkgIdentifier": {"PURL": purl},
    }


def document(left: list[dict[str, Any]], *stated: tuple[dict[str, Any], str]) -> dict[str, Any]:
    """Return a report with findings and modified findings."""
    modified = [{"Finding": item, "Status": status, "Statement": "why"} for item, status in stated]
    return {"Results": [{"Vulnerabilities": left}, {"ExperimentalModifiedFindings": modified}, {}]}


REBUILT = finding("CVE-1", "dpkg", "1+dhi1")
OTHER = finding("CVE-2", "curl", "8")


def test_a_stated_rebuilt_package_is_listed() -> None:
    """The other finding stays."""
    rows, problems = vv.hidden(document([REBUILT, OTHER]), document([OTHER], (REBUILT, "not_affected")))
    assert problems == []
    assert [(row["id"], row["package"], row["justification"]) for row in rows] == [("CVE-1", "dpkg", "why")]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (document([OTHER]), document([], (OTHER, "not_affected"))),
        (document([REBUILT]), document([], (REBUILT, "under_investigation"))),
        (document([REBUILT]), document([])),
        (document([]), document([OTHER])),
    ],
    ids=["not rebuilt", "other status", "no statement", "new finding"],
)
def test_anything_else_is_not_trusted(before: dict[str, Any], after: dict[str, Any], tmp_path: Path) -> None:
    """The caller keeps the unfiltered report, and nothing is written."""
    paths = [tmp_path / name for name in ("before", "after", "out")]
    paths[0].write_text(json.dumps(before))
    paths[1].write_text(json.dumps(after))
    assert vv.main(["report", *map(str, paths)]) == 1
    assert not paths[2].exists()


def test_the_list_reaches_the_log_and_the_artifact(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A reader sees what was hidden and why."""
    (tmp_path / "before").write_text(json.dumps(document([REBUILT])))
    (tmp_path / "after").write_text(json.dumps(document([], (REBUILT, "not_affected"))))
    assert vv.main(["report", *(str(tmp_path / name) for name in ("before", "after", "out"))]) == 0
    assert "CVE-1 HIGH dpkg 1+dhi1: why" in capsys.readouterr().out
    assert json.loads((tmp_path / "out").read_text())[0]["id"] == "CVE-1"


def index(location: str = "pkg/deb/debian/dpkg/dpkg.vex.json") -> dict[str, Any]:
    """Return a vendor index with two packages."""
    names = {"dpkg": location, "curl": "pkg/deb/debian/curl/curl.vex.json"}
    return {"packages": [{"id": f"pkg:deb/debian/{n}", "location": p, "format": "openvex"} for n, p in names.items()]}


def test_only_the_needed_statements_are_downloaded(tmp_path: Path) -> None:
    """The full repository is over 3 GB. A package without the mark is not asked for."""
    asked: list[str] = []

    def get(url: str) -> bytes:
        """Answer from memory."""
        asked.append(url.removeprefix(vv.SOURCE))
        return json.dumps(index()).encode() if url.endswith("index.json") else b"{}"

    assert vv.fetch(document([REBUILT, OTHER]), tmp_path / "home", tmp_path / "cache", get) == 1
    assert asked == ["/index.json", "/pkg/deb/debian/dpkg/dpkg.vex.json"]
    root = tmp_path / "cache" / "vex" / "repositories" / "dhi" / "0.1"
    assert (root / "pkg/deb/debian/dpkg/dpkg.vex.json").read_bytes() == b"{}"
    assert [entry["id"] for entry in json.loads((root / "index.json").read_text())["packages"]] == ["pkg:deb/debian/dpkg"]
    assert "name: dhi" in (tmp_path / "home" / ".trivy" / "vex" / "repository.yaml").read_text()


@pytest.mark.parametrize("location", ["../../etc/passwd", "pkg/../../x.json", "/abs.json", "osv/x.json"])
def test_a_location_stays_in_the_repository(location: str) -> None:
    """The index is remote data and names the files to write."""
    with pytest.raises(ValueError, match="unexpected location"):
        vv.select(index(location), {"pkg:deb/debian/dpkg"})


def test_no_vendor_data_is_an_error_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The scan then runs without the filter. A download is tried three times."""
    calls: list[str] = []

    class Broken:
        """An opener on a broken network."""

        def open(self, url: str, timeout: int) -> None:
            """Fail."""
            calls.append(url)
            raise urllib.error.URLError("down")

    monkeypatch.setattr(vv, "https_only", Broken)
    monkeypatch.setattr(vv, "pause", lambda _: None)
    (tmp_path / "report").write_text(json.dumps(document([REBUILT])))
    assert vv.main(["fetch", str(tmp_path / "report"), str(tmp_path / "home"), str(tmp_path / "cache")]) == 1
    assert len(calls) == 3


def test_only_https_is_opened() -> None:
    """urlopen would read a local file."""
    assert vv.https_only().open("file:///etc/hostname") is None


def answering(monkeypatch: pytest.MonkeyPatch, answer: bytes | int) -> list[str]:
    """Answer every request with a body, or with an HTTP error status, and return the requests."""
    calls: list[str] = []

    class Server:
        """An opener with one answer."""

        def open(self, url: str, timeout: int) -> io.BytesIO:
            """Give the body, or fail with the status."""
            calls.append(url)
            if isinstance(answer, int):
                raise urllib.error.HTTPError(url, answer, "no", Message(), None)
            return io.BytesIO(answer)

    monkeypatch.setattr(vv, "https_only", Server)
    monkeypatch.setattr(vv, "pause", lambda _: None)
    return calls


@pytest.mark.parametrize(("status", "requests"), [(404, 1), (403, 1), (429, 3), (503, 3)])
def test_a_client_error_is_not_retried(monkeypatch: pytest.MonkeyPatch, status: int, requests: int) -> None:
    """Only a rate limit and a server error can pass on the next try (CI-054)."""
    calls = answering(monkeypatch, status)
    with pytest.raises(urllib.error.HTTPError):
        vv.download("https://example.invalid/x")
    assert len(calls) == requests


def test_a_body_over_the_cap_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """The data is remote, so its size is bounded."""
    monkeypatch.setattr(vv, "MAX_BYTES", 4, raising=False)
    calls = answering(monkeypatch, b"12345")
    with pytest.raises(ValueError, match="more than 4 bytes"):
        vv.download("https://example.invalid/x")
    assert len(calls) == 1
    answering(monkeypatch, b"1234")
    assert vv.download("https://example.invalid/x") == b"1234"
