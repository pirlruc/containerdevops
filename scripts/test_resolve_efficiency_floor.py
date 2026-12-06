"""Tests for the minimum Docker image efficiency floor resolver."""

from __future__ import annotations

import importlib.util
import runpy
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_resolver() -> ModuleType:
    """Load the hyphenated ``resolve-efficiency-floor.py`` script as a module.

    Returns:
        Imported resolver module.

    Raises:
        RuntimeError: If the module spec cannot be created from the script path.
    """
    script_path = Path(__file__).with_name("resolve-efficiency-floor.py")
    spec = importlib.util.spec_from_file_location(
        "resolve_efficiency_floor", script_path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"unable to load spec for {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


RESOLVER = _load_resolver()
TODAY = "2026-12-06"


def _entry_yaml(overrides: dict[str, str | None]) -> str:
    """Render a single ``DOCKER-PERF-001`` YAML list item with field overrides.

    Args:
        overrides: Mapping of field names to raw YAML scalars, or None to omit.

    Returns:
        Rendered YAML list item text.
    """
    fields: dict[str, str | None] = {
        "id": "DOCKER-PERF-001",
        "key": "min_image_efficiency_percent",
        "org_default": "95",
        "repo_value": "90",
        "epic": "CDO-EFF-001",
        "approved_by": "Lead",
        "review": "2026-12-31",
    }
    fields.update(overrides)
    lines = [f"    {k}: {v}" for k, v in fields.items() if v is not None]
    lines[0] = "  -" + lines[0][3:]
    return "\n".join(lines) + "\n"


def _write_deviations(tmp_path: Path, body: str) -> Path:
    """Write a temporary deviations YAML file under ``tmp_path``.

    Args:
        tmp_path: Pytest temporary directory.
        body: YAML document content.

    Returns:
        Path to the created YAML file.
    """
    path = tmp_path / "guardrail-deviations.yml"
    path.write_text(body, encoding="utf-8")
    return path


def _run_cli(
    tmp_path: Path,
    *,
    org_default: str = "95",
    override: str = "",
    deviations: Path | None = None,
    today: str | None = TODAY,
    existing_output: str = "",
) -> tuple[int, Path]:
    """Invoke the resolver CLI against a temporary ``GITHUB_OUTPUT`` file.

    Args:
        tmp_path: Pytest temporary directory.
        org_default: Value for ``--org-default``.
        override: Value for ``--override``.
        deviations: Optional path for ``--deviations``.
        today: Optional ISO date for ``--today``.
        existing_output: Initial content written to ``--github-output``.

    Returns:
        Pair of ``(exit_code, github_output_path)``.
    """
    output_file = tmp_path / "github_output.txt"
    if existing_output:
        output_file.write_text(existing_output, encoding="utf-8")
    argv = [
        "--org-default",
        org_default,
        "--override",
        override,
        "--github-output",
        str(output_file),
    ]
    if deviations is not None:
        argv.extend(["--deviations", str(deviations)])
    if today is not None:
        argv.extend(["--today", today])
    return RESOLVER.main(argv), output_file


@pytest.mark.parametrize(
    ("org_default", "expected"),
    [("95", "95"), ("95.0", "95"), ("94.50", "94.5")],
)
def test_empty_override_uses_org_default(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    org_default: str,
    expected: str,
) -> None:
    """Empty override selects the vendored org default without reading YAML.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        monkeypatch: Pytest monkeypatch fixture.
        org_default: Raw ``--org-default`` input.
        expected: Expected formatted floor value.
    """
    monkeypatch.setitem(sys.modules, "yaml", None)
    code, output_file = _run_cli(
        tmp_path,
        org_default=org_default,
        override="",
        deviations=tmp_path / "missing.yml",
        existing_output="age=30\n",
    )
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.strip() == (
        f"min_image_efficiency_percent={expected} (vendored, DOCKER-PERF-001)"
    )
    assert output_file.read_text(encoding="utf-8") == f"age=30\nmin_eff={expected}\n"


@pytest.mark.parametrize(
    ("override", "expected"),
    [("95", "95"), ("98", "98"), ("98.5", "98.5"), ("100.0", "100")],
)
def test_stricter_or_equal_override_skips_deviations_and_yaml(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    override: str,
    expected: str,
) -> None:
    """Overrides at or above org default do not read deviations or import PyYAML.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        monkeypatch: Pytest monkeypatch fixture.
        override: Caller override value at or above ``95``.
        expected: Expected formatted output value.
    """
    monkeypatch.setitem(sys.modules, "yaml", None)
    code, output_file = _run_cli(
        tmp_path,
        org_default="95",
        override=override,
        deviations=tmp_path / "does-not-exist.yml",
    )
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.strip() == (
        f"Using caller min_image_efficiency_percent override={expected} "
        "(at or above org default 95)"
    )
    assert output_file.read_text(encoding="utf-8") == f"min_eff={expected}\n"


@pytest.mark.parametrize("bad_override", ["abc", "0", "-1", "100.1", "0.0", "95%"])
def test_invalid_override_fails_with_workflow_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_override: str,
) -> None:
    """Malformed or out-of-range overrides fail with a workflow error.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        bad_override: Invalid override string.
    """
    code, output_file = _run_cli(tmp_path, override=bad_override)
    captured = capsys.readouterr()
    assert code == 1
    assert captured.err == ""
    assert captured.out.strip() == (
        f"::error::min_image_efficiency_percent override '{bad_override}' "
        "is not a number in (0,100]"
    )
    assert not output_file.exists()


@pytest.mark.parametrize(
    ("org_default", "today", "expected_fragment"),
    [
        ("bad", TODAY, "org default 'bad' is not a number in (0,100]"),
        ("95", "not-a-date", "invalid --today date 'not-a-date'"),
    ],
)
def test_invalid_cli_arguments_fail_closed(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    org_default: str,
    today: str,
    expected_fragment: str,
) -> None:
    """Invalid ``--org-default`` or ``--today`` inputs emit ``::error::`` and exit 1.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        org_default: Value for ``--org-default``.
        today: Value for ``--today``.
        expected_fragment: Expected error text substring.
    """
    code, output_file = _run_cli(tmp_path, org_default=org_default, today=today)
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out.startswith("::error::")
    assert expected_fragment in captured.out
    assert not output_file.exists()


@pytest.mark.parametrize(
    ("override", "repo_value", "review_yaml", "expected_eff", "expected_review"),
    [
        ("94.5", "94.5", "2026-12-31", "94.5", "2026-12-31"),
        ("92", "92", '"2026-12-06"', "92", "2026-12-06"),
        ("92.0", '"92"', "2027-01-15", "92", "2027-01-15"),
    ],
)
def test_valid_below_default_deviation_emits_warning_and_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    override: str,
    repo_value: str,
    review_yaml: str,
    expected_eff: str,
    expected_review: str,
) -> None:
    """A matching approved deviation authorizes a below-default override.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        override: Caller override below ``95``.
        repo_value: YAML representation of ``repo_value``.
        review_yaml: YAML representation of ``review`` (date or quoted ISO string).
        expected_eff: Expected formatted ``min_eff`` value.
        expected_review: Expected ISO date in the warning message.
    """
    other = _entry_yaml({"id": "DOCKER-SEC-001", "key": "semgrep_dependency_pin"})
    matching = _entry_yaml(
        {
            "repo_value": repo_value,
            "approved_by": "Engineering Lead",
            "review": review_yaml,
        }
    )
    deviations = _write_deviations(tmp_path, f"deviations:\n{other}{matching}")
    code, output_file = _run_cli(
        tmp_path,
        org_default="95",
        override=override,
        deviations=deviations,
    )
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.strip() == (
        "::warning title=DOCKER-PERF-001::min_image_efficiency_percent override "
        f"{expected_eff} is below the org default 95; deviation epic CDO-EFF-001, "
        f"review {expected_review} (CI-067)"
    )
    assert output_file.read_text(encoding="utf-8") == f"min_eff={expected_eff}\n"


def test_missing_deviations_file_fails(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Missing deviations file fails with ``::error::`` and expected entry shape.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
    """
    missing = tmp_path / "missing-deviations.yml"
    code, output_file = _run_cli(tmp_path, override="90", deviations=missing)
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out.startswith("::error::")
    assert "not found" in captured.out
    assert "expected entry under deviations:" in captured.out
    assert not output_file.exists()


def test_missing_pyyaml_fails_citing_ci_035(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing PyYAML during below-default resolution fails citing CI-035.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        monkeypatch: Pytest monkeypatch fixture.
    """
    monkeypatch.setitem(sys.modules, "yaml", None)
    code, output_file = _run_cli(tmp_path, override="90")
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out.startswith("::error::")
    assert "CI-035" in captured.out
    assert not output_file.exists()


@pytest.mark.parametrize(
    ("overrides", "expected_fragment"),
    [
        ({"repo_value": "92"}, "mismatched 'repo_value'=92"),
        ({"org_default": "94"}, "mismatched 'org_default'=94"),
        ({"review": "2026-12-05"}, "expired 'review'=2026-12-05"),
        ({"epic": None}, "missing or empty 'epic'"),
        ({"approved_by": None}, "missing or empty 'approved_by'"),
        ({"repo_value": "true"}, "missing or invalid 'repo_value'"),
        ({"org_default": '"not-a-number"'}, "missing or invalid 'org_default'"),
        ({"review": '"2026-13-99"'}, "missing or invalid 'review'"),
        ({"review": "12345"}, "missing or invalid 'review'"),
        ({"key": "image_max_size_mb"}, "mismatched 'key'='image_max_size_mb'"),
        ({"id": "DOCKER-SEC-001"}, "no DOCKER-PERF-001 deviation found"),
    ],
)
def test_single_entry_deviation_failures(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    overrides: dict[str, str | None],
    expected_fragment: str,
) -> None:
    """Invalid or mismatched deviation fields fail and name the problem field.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        overrides: Field overrides applied to the base deviation entry.
        expected_fragment: Substring expected in the ``::error::`` output.
    """
    deviations = _write_deviations(tmp_path, "deviations:\n" + _entry_yaml(overrides))
    code, output_file = _run_cli(
        tmp_path, org_default="95", override="90", deviations=deviations
    )
    captured = capsys.readouterr()
    assert code == 1
    assert captured.err == ""
    assert captured.out.startswith("::error::")
    assert expected_fragment in captured.out
    assert "expected entry under deviations:" in captured.out
    assert not output_file.exists()


@pytest.mark.parametrize(
    ("yaml_body", "expected_fragment"),
    [
        (
            "deviations:\n" + _entry_yaml({}) + _entry_yaml({"epic": "CDO-EFF-002"}),
            "found 2",
        ),
        (
            "deviations:\n"
            + _entry_yaml({"key": "image_max_size_mb"})
            + _entry_yaml({"review": "2026-12-01"}),
            "expired 'review'=2026-12-01",
        ),
        ("deviations: [unclosed\n", "failed to read deviations file"),
        ("deviations: not-a-list\n", "must contain a 'deviations' list"),
    ],
)
def test_document_and_multi_entry_failures(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    yaml_body: str,
    expected_fragment: str,
) -> None:
    """Malformed YAML, duplicate matches, and closest-candidate diagnostics fail closed.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        yaml_body: Raw deviations YAML content.
        expected_fragment: Substring expected in the ``::error::`` output.
    """
    deviations = _write_deviations(tmp_path, yaml_body)
    code, output_file = _run_cli(
        tmp_path, org_default="95", override="90", deviations=deviations
    )
    captured = capsys.readouterr()
    assert code == 1
    assert captured.err == ""
    assert captured.out.startswith("::error::")
    assert expected_fragment in captured.out
    assert "expected entry under deviations:" in captured.out
    assert not output_file.exists()


def test_default_utc_today_and_script_entrypoint(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Running as ``__main__`` without ``--today`` resolves cleanly via UTC date.

    Args:
        tmp_path: Pytest temporary directory.
        capsys: Pytest stdout/stderr capture fixture.
        monkeypatch: Pytest monkeypatch fixture.
    """
    output_file = tmp_path / "main_output.txt"
    script_path = Path(__file__).with_name("resolve-efficiency-floor.py")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(script_path),
            "--org-default",
            "95",
            "--override",
            "",
            "--github-output",
            str(output_file),
        ],
    )
    with pytest.raises(SystemExit) as exc_info:
        runpy.run_path(str(script_path), run_name="__main__")
    captured = capsys.readouterr()
    assert exc_info.value.code == 0
    assert "min_image_efficiency_percent=95 (vendored, DOCKER-PERF-001)" in captured.out
    assert output_file.read_text(encoding="utf-8") == "min_eff=95\n"
