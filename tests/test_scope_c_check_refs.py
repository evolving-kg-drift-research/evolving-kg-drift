"""Regression tests for P5-01: reports/scope_c/check.py fails closed on missing/modified refs."""

from __future__ import annotations

import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHECK_PY = ROOT / "reports" / "scope_c" / "check.py"


def _load_mod() -> dict:
    return runpy.run_path(str(CHECK_PY))


def test_missing_reference_fails_without_creating_file(tmp_path: Path) -> None:
    mod = _load_mod()
    fn = mod["check_or_write_references"]
    with pytest.raises(FileNotFoundError, match="tables.tex"):
        fn(tmp_path, [("tables.tex", "x\n"), ("sources.json", "{}\n")])
    assert list(tmp_path.iterdir()) == []


def test_main_fails_before_reading_inputs_when_ref_missing(tmp_path: Path) -> None:
    mod = _load_mod()
    main = mod["main"]
    main.__globals__["HERE"] = tmp_path
    with pytest.raises(FileNotFoundError, match="tables.tex"):
        main([])
    assert list(tmp_path.iterdir()) == []


def test_modified_reference_fails_without_overwriting(tmp_path: Path) -> None:
    mod = _load_mod()
    fn = mod["check_or_write_references"]
    (tmp_path / "tables.tex").write_text("tampered\n", encoding="utf8")
    (tmp_path / "sources.json").write_text("{}\n", encoding="utf8")
    with pytest.raises(ValueError, match="tables.tex differs"):
        fn(tmp_path, [("tables.tex", "expected\n"), ("sources.json", "{}\n")])
    assert (tmp_path / "tables.tex").read_text(encoding="utf8") == "tampered\n"


def test_write_references_flag_creates_only_missing_files(tmp_path: Path) -> None:
    mod = _load_mod()
    fn = mod["check_or_write_references"]
    fn(
        tmp_path,
        [("tables.tex", "expected\n"), ("sources.json", "{}\n")],
        write_references=True,
    )
    assert (tmp_path / "tables.tex").read_text(encoding="utf8") == "expected\n"
    assert (tmp_path / "sources.json").read_text(encoding="utf8") == "{}\n"
