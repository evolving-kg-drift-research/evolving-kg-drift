"""Read-only audit of unextracted Stage 4.9 cache JSON files (INV-03: never modifies cache)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def main() -> None:
    base = Path("outputs/m1_s49_production_v5_20261209")
    cache_dir = base / "cache"
    extracted_path = base / "extracted_claims.jsonl"
    out_path = base / "s49_malformed_cache_audit.json"

    extracted_keys = {
        json.loads(line)["cache_key"]
        for line in extracted_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }

    findings: list[dict[str, Any]] = []
    for p in sorted(cache_dir.glob("*.json")):
        if p.stem in extracted_keys:
            continue
        rec = json.loads(p.read_text(encoding="utf-8"))
        text = ""
        try:
            text = rec["raw_response"]["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            text = ""
        parse_err = None
        try:
            json.loads(text)
        except Exception as exc:
            parse_err = str(exc)
        findings.append({
            "cache_key": p.stem,
            "recorded_at_utc": rec.get("recorded_at_utc"),
            "parse_error": parse_err,
            "raw_text_len": len(text),
            "raw_text_tail": text[-200:] if text else "",
        })

    payload = {
        "extracted_count": len(extracted_keys),
        "unextracted_cache_count": len(findings),
        "findings": findings,
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"CACHE_AUDIT_OK unextracted={len(findings)} out={out_path}")


if __name__ == "__main__":
    main()
