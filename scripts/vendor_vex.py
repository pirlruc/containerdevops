#!/usr/bin/env python3
"""Apply the "not affected" statements of the base-image vendor to an advisory scan.

Docker Hardened Images rebuild distribution packages and mark them with ``+dhi``
in the version. The vendor publishes OpenVEX statements for those packages.

``fetch`` reads a Trivy report and builds a small Trivy VEX repository with the
statements of the ``+dhi`` packages that have findings. The full repository is
over 3 GB unpacked.

``report`` compares the reports from before and after the filter. It lists every
hidden finding, and fails when a hidden finding is not a ``+dhi`` package that
the vendor calls not affected. The caller then keeps the unfiltered report.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

SOURCE = "https://raw.githubusercontent.com/docker-hardened-images/advisories/main"
MARK = "+dhi"
NAME = "dhi"
# The index is under 1 MiB. The cap stops an endless body.
MAX_BYTES = 16 * 1024 * 1024
LOCATION_RE = re.compile(r"pkg/[A-Za-z0-9@%_+.-]+(/[A-Za-z0-9@%_+.-]+)*\.json")
pause = time.sleep

Finding = dict[str, Any]
Key = tuple[str, str, str]


def findings(report: dict[str, Any], field: str = "Vulnerabilities") -> list[Finding]:
    """Return one kind of entry of every target in a Trivy report."""
    return [item for result in report.get("Results") or [] for item in result.get(field) or []]


def key(finding: Finding) -> Key:
    """Return what identifies a finding in two reports."""
    purl = finding.get("PkgIdentifier", {}).get("PURL", finding.get("PkgName", ""))
    return finding["VulnerabilityID"], purl, finding.get("InstalledVersion", "")


def package_id(finding: Finding) -> str:
    """Return the package URL without a version, as the index lists it."""
    purl = str(finding.get("PkgIdentifier", {}).get("PURL", ""))
    return purl.partition("?")[0].rpartition("@")[0]


def https_only() -> urllib.request.OpenerDirector:
    """Return an opener without the file and ftp handlers of urlopen."""
    opener = urllib.request.OpenerDirector()
    for handler in (urllib.request.HTTPSHandler, urllib.request.HTTPDefaultErrorHandler, urllib.request.HTTPErrorProcessor):
        opener.add_handler(handler())
    return opener


def _final(error: OSError) -> bool:
    """Tell whether the server refused the request, so a retry gets the same answer. 429 passes later."""
    return isinstance(error, urllib.error.HTTPError) and 400 <= error.code < 500 and error.code != 429


def _read(url: str) -> bytes:
    """Return the body of one request. A body over the cap is an error."""
    with https_only().open(url, timeout=30) as answer:
        body = bytes(answer.read(MAX_BYTES + 1))
    if len(body) > MAX_BYTES:
        raise ValueError(f"{url} has more than {MAX_BYTES} bytes")
    return body


def download(url: str, attempts: int = 3) -> bytes:
    """Return the body of an HTTPS URL. A transport failure is retried, a client error is not (CI-054)."""
    for attempt in range(1, attempts + 1):
        try:
            return _read(url)
        except OSError as error:
            if attempt == attempts or _final(error):
                raise
            pause(attempt)
    raise ValueError("attempts must be positive")


def select(index: dict[str, Any], wanted: set[str]) -> list[dict[str, str]]:
    """Return the index entries of the wanted packages. A location stays below ``pkg``."""
    entries = [entry for entry in index["packages"] if entry["id"] in wanted]
    for entry in entries:
        if ".." in entry["location"] or not LOCATION_RE.fullmatch(entry["location"]):
            raise ValueError(f"unexpected location in the vendor index: {entry['location']!r}")
    return entries


def fetch(report: dict[str, Any], home: Path, cache: Path, get: Callable[[str], bytes] = download) -> int:
    """Write the repository configuration and the statements that this report needs.

    Args:
        report: Trivy report without a filter.
        home: Data folder of Trivy, passed to it as XDG_DATA_HOME.
        cache: Cache folder of Trivy.
        get: Download function.

    Returns:
        The number of packages with statements.
    """
    wanted = {package_id(item) for item in findings(report) if MARK in item.get("InstalledVersion", "")}
    index = json.loads(get(f"{SOURCE}/index.json"))
    entries = select(index, wanted)
    folder = cache / "vex" / "repositories" / NAME
    with ThreadPoolExecutor(max_workers=8) as pool:
        bodies = pool.map(lambda entry: get(f"{SOURCE}/{entry['location']}"), entries)
        for entry, body in zip(entries, bodies, strict=True):
            target = folder / "0.1" / entry["location"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
    (folder / "0.1").mkdir(parents=True, exist_ok=True)
    (folder / "0.1" / "index.json").write_text(json.dumps({**index, "packages": entries}))
    location = {"url": f"{SOURCE}/unused.tar.gz"}
    version = {"spec_version": "0.1", "locations": [location], "update_interval": "24h"}
    manifest = {"name": NAME, "description": "Subset for one scan", "versions": [version]}
    (folder / "vex-repository.json").write_text(json.dumps(manifest))
    now = dt.datetime.now(dt.UTC).isoformat()
    (folder / "cache.json").write_text(json.dumps({"UpdatedAt": now, "ETags": {}}))
    config = home / ".trivy" / "vex" / "repository.yaml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(f"repositories:\n  - name: {NAME}\n    url: {SOURCE}\n    enabled: true\n")
    return len(entries)


def hidden(before: dict[str, Any], after: dict[str, Any]) -> tuple[list[dict[str, str]], list[str]]:
    """Return the hidden findings, and the reasons not to trust the filter."""
    stated = {key(item["Finding"]): item for item in findings(after, "ExperimentalModifiedFindings")}
    left = {key(item) for item in findings(after)}
    rows: list[dict[str, str]] = []
    problems = [f"{item[0]} in {item[1]} is new after the filter" for item in left - {key(f) for f in findings(before)}]
    for item in findings(before):
        if key(item) in left:
            continue
        statement = stated.get(key(item), {})
        row = {
            "id": item["VulnerabilityID"],
            "package": item.get("PkgName", ""),
            "version": item.get("InstalledVersion", ""),
            "severity": item.get("Severity", ""),
            "status": statement.get("Status", "no statement"),
            "justification": statement.get("Statement", ""),
        }
        rows.append(row)
        if MARK not in row["version"] or row["status"] != "not_affected":
            problems.append(f"{row['id']} in {row['package']} {row['version']} is hidden: {row['status']}")
    return rows, problems


def report(before: Path, after: Path, out: Path) -> int:
    """List the hidden findings in the log and in ``out``. Return 1 when one is not covered."""
    rows, problems = hidden(json.loads(before.read_text()), json.loads(after.read_text()))
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    out.write_text(json.dumps(rows, indent=2) + "\n")
    print(f"{len(rows)} findings are not affected, by the statement of the image vendor:")
    for row in rows:
        print("  {id} {severity} {package} {version}: {justification}".format(**row))
    return 0


def main(argv: list[str]) -> int:
    """Run one of the two subcommands."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("fetch")
    one.add_argument("report", type=Path)
    one.add_argument("home", type=Path)
    one.add_argument("cache", type=Path)
    two = commands.add_parser("report")
    two.add_argument("before", type=Path)
    two.add_argument("after", type=Path)
    two.add_argument("out", type=Path)
    options = parser.parse_args(argv)
    if options.command == "report":
        return report(options.before, options.after, options.out)
    try:
        count = fetch(json.loads(options.report.read_text()), options.home, options.cache)
    except (OSError, ValueError, KeyError) as error:
        print(f"the vendor statements are not available: {error}", file=sys.stderr)
        return 1
    print(f"vendor statements for {count} packages")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
