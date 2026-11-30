"""Replay the frozen DEV-04B scope from disk. No network or production stage."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from email.utils import parsedate_to_datetime
from pathlib import Path

from bs4 import BeautifulSoup

import s410_dev04_archive_probe as p
from s410_dev04_verify import decode_wire
from kg_pipeline.evidence import NFC_NORMALIZATION_VERSION, normalize_clean_text
from kg_pipeline.hashing import sha256_json, sha256_text
from kg_pipeline.inventory import extract_body

OUT = p.REPO / "docs/audit/S410-DEV-04B" / p.RUN_ID


def extract_page(html: Path) -> tuple[str, str]:
    legacy = extract_body(html, "text/html")
    if legacy["selector"] != "article":
        raise ValueError(f"No article selector: {html}")
    body = legacy["body_text"]
    soup = BeautifulSoup(html.read_bytes().decode("utf-8"), "html.parser")
    article = soup.select_one("article")
    parts = []
    for selector in ("h1.title-detail", "p.description"):
        external = [node for node in soup.select(selector) if article not in node.parents]
        if len(external) > 1:
            return body, ""
        if external:
            parts.append(external[0].get_text(" ", strip=True))
    expanded = re.sub(r"\s+", " ", " ".join([*parts, body])).strip()
    return body, normalize_clean_text(expanded, NFC_NORMALIZATION_VERSION)


def audit_hashes() -> list[dict]:
    labels = p.load_adjudicated_index()
    rows = []
    with (p.DEV01_DIR / "claim_trace.csv").open(encoding="utf-8") as source:
        for row in csv.DictReader(source):
            rid = row["reading_id"]
            text = (p.ARTICLES_DIR / f"{rid}.txt").read_text(encoding="utf-8")
            assert sha256_text(text) == row["delivered_text_sha256"]
            hashes = []
            for span in labels[rid, int(row["claim_index"])]["evidence_spans"]:
                snippet = text[span["start"]:span["end"]]
                assert snippet == span["text"]
                hashes.append(sha256_text(snippet))
            digest = sha256_json(hashes)
            assert len(hashes) == int(row["span_count"]) and digest == row["span_text_hash_computed"]
            rows.append(dict(claim_id=row["claim_id"], ordered_hashes=hashes, aggregate=digest))
    assert len(rows) == len({row["claim_id"] for row in rows}) == 319
    return rows


def replay(reverse: bool) -> dict:
    controls = {}
    for entries in p.load_known_captures().values():
        for entry in entries:
            digest = entry["raw_blob_sha256"]
            path = p.BLOB_DIR / digest[:2] / f"{digest}.bin"
            assert p.sha256_file(path) == digest
            body, expanded = extract_page(path)
            assert sha256_text(body) == entry["body_text_sha256"] and expanded.endswith(
                normalize_clean_text(body, NFC_NORMALIZATION_VERSION))
            controls[entry["source_version_id"]] = sha256_text(expanded)
    assert len(controls) == 33
    claims = p.load_lock()["claims"]
    logs = p.read_log()
    captures = {}
    pages = {}
    for e in reversed(logs) if reverse else logs:
        assert e["http_status"] == 200 and e["outcome"] == "CAPTURE_FOUND"
        stamp = parsedate_to_datetime(e["memento_datetime_header"])
        assert p.parse_iso(e["capture_utc"]) == stamp
        assert e["final_url"] == f"https://web.archive.org/web/{p.ts14(stamp)}id_/{e['url']}"
        wire = p.REPO / e["raw_path"]
        assert p.sha256_file(wire) == e["raw_sha256"]
        data, _ = decode_wire(wire.read_bytes())
        assert data is not None
        import hashlib
        html = p.RUN_DIR / "decoded_html" / (hashlib.sha256(data).hexdigest() + ".html")
        assert html.read_bytes() == data
        if html not in pages:
            pages[html] = extract_page(html)[1]
        key = (e["url"], e["capture_utc"])
        value = (e["raw_sha256"], pages[html])
        assert key not in captures or captures[key] == value
        captures[key] = value
    assert len(claims) == 36 and len(pages) == 28
    traces = []
    for c in claims:
        candidates = []
        for (url, stamp), (raw_hash, text) in sorted(captures.items()):
            if url != c["primary_url"]:
                continue
            offsets = []
            statuses = []
            for s in c["spans"]:
                status, start = p.locate_span(text, s["text"])
                if status == "SPAN_FOUND":
                    end = start + len(s["text"])
                    assert sha256_text(text[start:end]) == s["text_sha256"]
                    offsets.append([start, end])
                statuses.append(status if text else "EXTRACTION_AMBIGUOUS")
            assert statuses
            candidates.append(dict(time=stamp, raw_sha256=raw_hash, text_sha256=sha256_text(text),
                                   statuses=statuses, offsets=offsets, match=len(offsets) == len(statuses)))
        passing = [item for item in candidates if item["match"]]
        chosen = min(passing, key=lambda item: p.parse_iso(item["time"])) if passing else None
        traces.append(dict(claim_id=c["claim_id"], url=c["primary_url"], candidates=candidates,
                           verified_capture=chosen, cutoffs={k: bool(chosen and p.parse_iso(chosen["time"])
                           <= p.parse_iso(v)) for k, v in p.CUTOFFS}))
    return dict(control_hashes=controls, capture_versions=len(captures), traces=traces)


def main() -> None:
    lock = json.loads((OUT / "scope_lock.json").read_bytes())
    for name, digest in lock["inputs"].items():
        assert p.sha256_file(p.REPO / name) == digest
    audits = audit_hashes()
    result = replay(False)
    assert result == replay(True)
    result["hash_audit"] = audits
    result["script_sha256"] = p.sha256_file(Path(__file__))
    result["lock_sha256"] = p.sha256_file(OUT / "scope_lock.json")
    payload = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path = OUT / "offline_trace.json"
    if path.exists():
        assert path.read_bytes() == payload.encode()
    else:
        with path.open("xb") as handle:
            handle.write(payload.encode())
    print(Counter(bool(t["verified_capture"]) for t in result["traces"]), path.name, p.sha256_file(path))


if __name__ == "__main__":
    main()
