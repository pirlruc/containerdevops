#!/usr/bin/env python3
"""Resolve the minimum Docker image efficiency percentage for CI builds.

Validates optional caller overrides against the vendored org default
(DOCKER-PERF-001) and, when below default, verifies a matching approved
deviation entry in ``docs/guardrail-deviations.yml`` (CI-067).
"""

from __future__ import annotations

import argparse
import datetime as dt
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GUARDRAIL_ID = "DOCKER-PERF-001"
THRESHOLD_KEY = "min_image_efficiency_percent"
NUMBER_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)?\Z")


@dataclass(frozen=True)
class EfficiencyRequest:
    """Validated numeric inputs for resolving a below-default override.

    Attributes:
        override_text: Normalized caller override string.
        override_value: Parsed float value of the caller override.
        org_default_text: Normalized org default string.
        org_default_value: Parsed float value of the org default.
        today: UTC date used to evaluate deviation review deadlines.
    """

    override_text: str
    override_value: float
    org_default_text: str
    org_default_value: float
    today: dt.date


def _format_number(raw: str) -> str:
    """Format a validated numeric string without trailing decimal noise.

    Args:
        raw: Numeric string matching ``NUMBER_RE``.

    Returns:
        Canonical string representation (for example ``95`` or ``94.5``).
    """
    if "." not in raw:
        return str(int(raw))
    whole, frac = raw.split(".", 1)
    frac_trimmed = frac.rstrip("0")
    whole_norm = str(int(whole))
    return f"{whole_norm}.{frac_trimmed}" if frac_trimmed else whole_norm


def _parse_percent(raw: str) -> tuple[str, float] | None:
    """Parse and validate a percentage string in the interval (0, 100].

    Args:
        raw: Raw percentage string.

    Returns:
        Pair of ``(formatted_text, float_value)``, or None when invalid.
    """
    if not NUMBER_RE.fullmatch(raw):
        return None
    value = float(raw)
    if not (0.0 < value <= 100.0):
        return None
    return _format_number(raw), value


def _parse_today(raw: str | None) -> dt.date | None:
    """Parse an optional ISO date override, defaulting to today in UTC.

    Args:
        raw: Optional ``YYYY-MM-DD`` string, or None for current UTC date.

    Returns:
        Parsed UTC date, or None when ``raw`` is not a valid ISO date.
    """
    if raw is None:
        return dt.datetime.now(dt.UTC).date()
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        return None


def _parse_yaml_number(value: object) -> float | None:
    """Parse a finite numeric YAML field, rejecting booleans.

    Args:
        value: Raw field value loaded from YAML.

    Returns:
        Parsed finite float, or None when missing or non-numeric.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _parse_review_date(value: object) -> dt.date | None:
    """Parse a YAML review date from a date object or ISO string.

    Args:
        value: Raw ``review`` value loaded from YAML.

    Returns:
        Parsed date, or None when missing or malformed.
    """
    if type(value) is dt.date:
        return value
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value.strip())
    except ValueError:
        return None


def _expected_shape(req: EfficiencyRequest) -> str:
    """Build the expected deviation entry snippet for error messages.

    Args:
        req: Validated override and org-default request values.

    Returns:
        Single-line description of the required YAML deviation entry.
    """
    return (
        "expected entry under deviations: "
        f"{{id: {GUARDRAIL_ID}, key: {THRESHOLD_KEY}, "
        f"org_default: {req.org_default_text}, "
        f"repo_value: {req.override_text}, "
        "epic: <EPIC-ID>, approved_by: <approver>, "
        f"review: YYYY-MM-DD (>= {req.today.isoformat()})}}"
    )


def _check_number_field(
    entry: dict[str, Any],
    field: str,
    expected_num: float,
    expected_text: str,
) -> str | None:
    """Validate a numeric deviation entry field against an expected value.

    Args:
        entry: Deviation entry mapping.
        field: Field name to inspect.
        expected_num: Expected numeric value.
        expected_text: Formatted expected value for error output.

    Returns:
        Problem description, or None when the field matches.
    """
    raw = entry.get(field)
    parsed = _parse_yaml_number(raw)
    if parsed is None:
        return f"missing or invalid '{field}' (expected {expected_text})"
    if parsed != expected_num:
        return f"mismatched '{field}'={raw!r} (expected {expected_text})"
    return None


def _check_text_field(entry: dict[str, Any], field: str) -> str | None:
    """Validate that a deviation entry field is a non-empty string.

    Args:
        entry: Deviation entry mapping.
        field: Field name to inspect.

    Returns:
        Problem description, or None when present and non-empty.
    """
    raw = entry.get(field)
    if not isinstance(raw, str) or not raw.strip():
        return f"missing or empty '{field}'"
    return None


def _check_review_field(entry: dict[str, Any], today: dt.date) -> str | None:
    """Validate that a deviation entry review date is on or after today.

    Args:
        entry: Deviation entry mapping.
        today: Current UTC date threshold.

    Returns:
        Problem description, or None when the review date is valid.
    """
    raw = entry.get("review")
    review_date = _parse_review_date(raw)
    if review_date is None:
        return f"missing or invalid 'review'={raw!r} (expected YYYY-MM-DD)"
    if review_date < today:
        return f"expired 'review'={review_date.isoformat()} (must be >= {today.isoformat()})"
    return None


def _entry_problems(entry: dict[str, Any], req: EfficiencyRequest) -> list[str]:
    """Collect validation problems for one DOCKER-PERF-001 candidate entry.

    Args:
        entry: Candidate deviation mapping with ``id == DOCKER-PERF-001``.
        req: Validated override and org-default request values.

    Returns:
        List of human-readable field problems; empty means a valid match.
    """
    key_raw = entry.get("key")
    key_problem = (
        None
        if key_raw == THRESHOLD_KEY
        else f"mismatched 'key'={key_raw!r} (expected {THRESHOLD_KEY!r})"
    )
    checks = (
        key_problem,
        _check_number_field(entry, "repo_value", req.override_value, req.override_text),
        _check_number_field(
            entry, "org_default", req.org_default_value, req.org_default_text
        ),
        _check_text_field(entry, "epic"),
        _check_text_field(entry, "approved_by"),
        _check_review_field(entry, req.today),
    )
    return [problem for problem in checks if problem is not None]


def _import_yaml() -> Any | None:
    """Import PyYAML lazily when below-default deviation validation is needed.

    Returns:
        The imported ``yaml`` module, or None if PyYAML is unavailable.
    """
    try:
        import yaml
    except ImportError:
        return None
    return yaml


def _parse_deviations_document(
    yaml_mod: Any,
    path: Path,
) -> list[dict[str, Any]] | str:
    """Read and validate the top-level ``deviations`` list in ``path``.

    Args:
        yaml_mod: Imported PyYAML module.
        path: Path to an existing deviations YAML file.

    Returns:
        List of deviation mappings on success, or an error string on failure.
    """
    try:
        loaded = yaml_mod.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml_mod.YAMLError) as exc:
        return f"failed to read deviations file '{path}': {exc}"
    raw_entries = loaded.get("deviations") if isinstance(loaded, dict) else None
    if not isinstance(raw_entries, list):
        return f"deviations file '{path}' must contain a 'deviations' list"
    return [item for item in raw_entries if isinstance(item, dict)]


def _load_deviations(path: Path) -> list[dict[str, Any]] | str:
    """Load deviation entries from a YAML file using a lazy PyYAML import.

    Args:
        path: Path to the deviations YAML file.

    Returns:
        List of deviation mappings on success, or an error string on failure.
    """
    yaml_mod = _import_yaml()
    if yaml_mod is None:
        return f"PyYAML is required to validate below-default {THRESHOLD_KEY} deviations (CI-035)"
    if not path.is_file():
        return f"deviations file '{path}' not found"
    return _parse_deviations_document(yaml_mod, path)


def _format_deviation_error(
    scored: list[tuple[dict[str, Any], list[str]]],
    match_count: int,
    deviations_path: Path,
    req: EfficiencyRequest,
) -> str:
    """Format a GitHub Actions error message for an unmatched deviation check.

    Args:
        scored: Pairs of ``(entry, problems)`` for ``DOCKER-PERF-001`` entries.
        match_count: Number of fully matching entries.
        deviations_path: Path to the deviations YAML file.
        req: Validated override and org-default request values.

    Returns:
        Workflow ``::error::`` command line describing the failure.
    """
    shape = _expected_shape(req)
    if match_count > 1:
        return (
            f"::error::expected exactly one matching {GUARDRAIL_ID} deviation for "
            f"{THRESHOLD_KEY}={req.override_text}, found {match_count} in "
            f"'{deviations_path}'; {shape}"
        )
    if not scored:
        return (
            f"::error::no {GUARDRAIL_ID} deviation found in '{deviations_path}' "
            f"for {THRESHOLD_KEY} override {req.override_text} "
            f"(below org default {req.org_default_text}); {shape}"
        )
    _, problems = min(
        scored,
        key=lambda item: (item[0].get("key") != THRESHOLD_KEY, len(item[1])),
    )
    detail = "; ".join(problems)
    return (
        f"::error::{GUARDRAIL_ID} deviation in '{deviations_path}' does not "
        f"authorize {THRESHOLD_KEY} override {req.override_text} "
        f"(org default {req.org_default_text}): {detail}; {shape}"
    )


def _score_candidates(
    entries: list[dict[str, Any]],
    req: EfficiencyRequest,
) -> list[tuple[dict[str, Any], list[str]]]:
    """Score every ``DOCKER-PERF-001`` deviation entry against ``req``.

    Args:
        entries: Parsed deviation mappings from YAML.
        req: Validated override and org-default request values.

    Returns:
        List of ``(entry, problems)`` tuples for matching guardrail IDs.
    """
    return [
        (entry, _entry_problems(entry, req))
        for entry in entries
        if entry.get("id") == GUARDRAIL_ID
    ]


def _resolve_below_default(
    req: EfficiencyRequest,
    deviations_path: Path,
) -> tuple[str | None, str]:
    """Validate a below-default override against ``guardrail-deviations.yml``.

    Args:
        req: Validated override and org-default request values.
        deviations_path: Path to the deviations YAML file.

    Returns:
        Pair of ``(resolved_value, stdout_message)``. ``resolved_value`` is
        None when validation fails.
    """
    loaded = _load_deviations(deviations_path)
    if isinstance(loaded, str):
        suffix = "" if "CI-035" in loaded else f"; {_expected_shape(req)}"
        return None, f"::error::{loaded}{suffix}"
    scored = _score_candidates(loaded, req)
    matches = [entry for entry, problems in scored if not problems]
    if len(matches) == 1:
        matched = matches[0]
        epic = str(matched["epic"]).strip()
        review_text = str(matched["review"]).strip()
        warning = (
            f"::warning title={GUARDRAIL_ID}::{THRESHOLD_KEY} override "
            f"{req.override_text} is below the org default {req.org_default_text}; "
            f"deviation epic {epic}, review {review_text} (CI-067)"
        )
        return req.override_text, warning
    return None, _format_deviation_error(scored, len(matches), deviations_path, req)


def resolve_floor(
    org_default_raw: str,
    override_raw: str,
    deviations_path: Path,
    today: dt.date,
) -> tuple[str | None, str]:
    """Resolve the effective efficiency floor and its status message.

    Args:
        org_default_raw: Raw org-default efficiency percentage string.
        override_raw: Raw caller override string (empty uses org default).
        deviations_path: Path to the guardrail deviations YAML file.
        today: UTC date used to check deviation review dates.

    Returns:
        Pair of ``(resolved_value, stdout_message)``. ``resolved_value`` is
        None when validation fails.
    """
    parsed_default = _parse_percent(org_default_raw.strip())
    if parsed_default is None:
        return (
            None,
            f"::error::{THRESHOLD_KEY} org default '{org_default_raw}' is not a number in (0,100]",
        )
    default_text, default_num = parsed_default
    if not override_raw:
        return (
            default_text,
            f"{THRESHOLD_KEY}={default_text} (vendored, {GUARDRAIL_ID})",
        )
    parsed_override = _parse_percent(override_raw)
    if parsed_override is None:
        return (
            None,
            f"::error::{THRESHOLD_KEY} override '{override_raw}' is not a number in (0,100]",
        )
    override_text, override_num = parsed_override
    if override_num >= default_num:
        message = (
            f"Using caller {THRESHOLD_KEY} override={override_text} "
            f"(at or above org default {default_text})"
        )
        return override_text, message
    request = EfficiencyRequest(
        override_text=override_text,
        override_value=override_num,
        org_default_text=default_text,
        org_default_value=default_num,
        today=today,
    )
    return _resolve_below_default(request, deviations_path)


def _write_github_output(path: Path, value: str) -> None:
    """Append the resolved ``min_eff`` output line to ``path``.

    Args:
        path: Path to the GitHub Actions output file.
        value: Formatted minimum efficiency percentage.
    """
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"min_eff={value}\n")


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser.

    Returns:
        Configured ``ArgumentParser`` instance.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--org-default",
        required=True,
        help="Vendored org-default min_image_efficiency_percent value.",
    )
    parser.add_argument(
        "--override",
        default="",
        help="Optional caller override (empty uses --org-default).",
    )
    parser.add_argument(
        "--deviations",
        type=Path,
        default=Path("docs/guardrail-deviations.yml"),
        help="Path to guardrail-deviations.yml for below-default overrides.",
    )
    parser.add_argument(
        "--github-output",
        type=Path,
        required=True,
        help="Path to the GITHUB_OUTPUT file to append min_eff=<value> to.",
    )
    parser.add_argument(
        "--today",
        default=None,
        help="Override current UTC date (YYYY-MM-DD) for deterministic tests.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the efficiency floor resolver CLI.

    Args:
        argv: Optional CLI argument list; defaults to ``sys.argv[1:]``.

    Returns:
        Exit status code (0 on success, 1 on validation failure).
    """
    args = build_parser().parse_args(argv)
    today = _parse_today(args.today)
    if today is None:
        print(f"::error::invalid --today date '{args.today}' (expected YYYY-MM-DD)")
        return 1
    resolved, message = resolve_floor(
        args.org_default,
        args.override,
        args.deviations,
        today,
    )
    print(message)
    if resolved is None:
        return 1
    _write_github_output(args.github_output, resolved)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
