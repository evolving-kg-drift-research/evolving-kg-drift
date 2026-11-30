"""Offline tests for the S410-DEV-04 probe and verifier helpers (no archive access)."""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import s410_dev04_archive_probe as probe  # noqa: E402
import s410_dev04_verify as verify  # noqa: E402


def test_find_all_counts_overlapping_occurrences() -> None:
    assert probe.find_all("aXaXa", "aXa") == [0, 2]


def test_locate_span_reports_absent_found_and_ambiguous() -> None:
    assert probe.locate_span("abc", "zz") == ("SPAN_ABSENT", None)
    assert probe.locate_span("xxbcyy", "bc") == ("SPAN_FOUND", 2)
    assert probe.locate_span("abcabc", "bc") == ("SPAN_AMBIGUOUS", None)


def test_decode_wire_undoes_gzip_and_passes_plain_bytes_through() -> None:
    html = "<html><body>Giải thưởng</body></html>".encode("utf-8")
    assert verify.decode_wire(gzip.compress(html)) == (html, "gzip")
    assert verify.decode_wire(html) == (html, "identity")
    assert verify.decode_wire(b"\x1f\x8b\x08 not-a-gzip-stream")[1] == "GZIP_DECODE_ERROR"


def test_capture_url_parsing_and_wayback_request_format() -> None:
    url = "https://vnexpress.net/a-1.html"
    final = f"https://web.archive.org/web/20251112083702id_/{url}"
    assert probe.parse_capture_url(final) == ("20251112083702", url)
    assert probe.wayback_request_url("20251112083702", url) == final
    assert probe.parse_capture_url("https://example.org/") is None
