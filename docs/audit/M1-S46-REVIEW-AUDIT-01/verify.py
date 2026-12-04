"""Read-only re-check of M1-S46-HANDOFF-V3-02 and M1-S46-AI-CALIBRATION-REVIEW-01.

Usage: python docs/audit/M1-S46-REVIEW-AUDIT-01/verify.py <repo_root>
Stdlib only (pyarrow is not needed); prints one JSON summary; no writes, no network.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def check_handoff(root: Path, ws: Path) -> dict:
    new_dir = root / "docs/audit/M1-S46-HANDOFF-V3-02"
    old_dir = root / "docs/audit/M1-S45-PARSER-V3-REPLAY-01"
    manifest = json.loads((new_dir / "handoff_manifest.json").read_text(encoding="utf-8"))
    out: dict = {"file_sha_and_rows": {}, "prior_untouched": {}, "field_diffs_besides_locator": {}}
    for key, ref in manifest["files"].items():
        data = (root / ref["path"]).read_bytes()
        out["file_sha_and_rows"][key] = sha(data) == ref["sha256"] and len(load(root / ref["path"])) == ref["rows"]
    parts = ("eligible", "out_of_window", "blocked")
    new = {k: load(new_dir / f"review_queue_v3_02_{k}.jsonl") for k in parts}
    old = {k: load(old_dir / f"review_queue_v3_{k}.jsonl") for k in parts}
    for k in parts:
        out["prior_untouched"][k] = sha((old_dir / f"review_queue_v3_{k}.jsonl").read_bytes()) == manifest["files"][k]["prior_sha256"]
        diffs: Counter = Counter()
        assert [r["body_variant_id"] for r in new[k]] == [r["body_variant_id"] for r in old[k]], k
        for a, b in zip(new[k], old[k]):
            a, b = dict(a), dict(b)
            assert a.pop("prior_body_file") == b["body_file"]
            a.pop("body_file")
            b.pop("body_file")
            diffs.update(f for f in set(a) | set(b) if a.get(f) != b.get(f))
        out["field_diffs_besides_locator"][k] = dict(diffs)
    rows = [r for k in parts for r in new[k]]
    ids = [r["body_variant_id"] for r in rows]
    bad_files = sum(sha((ws / r["body_file"]).read_bytes()) != r["body_text_sha256"] for r in rows)
    in_window = Counter((k, m["in_window"]) for k in parts for r in new[k] for m in r["memberships"])
    labels_empty = all(
        r["review_template"]["reviewer_id"] is None and r["review_template"]["domain_relevant"] is None for r in rows
    )
    cal = load(new_dir / "calibration_batch_60_v3_02.jsonl")
    mapping = load(old_dir / "calibration_batch_60_v2_to_v3_mapping.jsonl")
    eligible = {r["body_variant_id"] for r in new["eligible"]}
    out.update(
        bodies=len(ids),
        unique_bodies=len(set(ids)),
        body_file_sha_mismatch=bad_files,
        memberships_by_partition_and_window={f"{k}|{w}": n for (k, w), n in sorted(in_window.items())},
        labels_empty=labels_empty,
        calibration_rows=len(cal),
        calibration_subset_of_eligible={r["body_variant_id"] for r in cal} <= eligible,
        calibration_equals_v2_to_v3_mapping={r["body_variant_id"] for r in cal} == {m["new_body_variant_id"] for m in mapping},
        calibration_strata=dict(Counter(r["calibration_stratum"] for r in cal)),
        calibration_months=len({r["calibration_month"] for r in cal}),
        template_keys_eligible=sorted(new["eligible"][0]["review_template"]),
        template_keys_calibration=sorted(cal[0]["review_template"]),
    )
    return out


def check_ai_review(root: Path, ws: Path) -> dict:
    ai_dir = root / "docs/audit/M1-S46-AI-CALIBRATION-REVIEW-01"
    batch = load(root / "docs/audit/M1-S46-HANDOFF-V3-02/calibration_batch_60_v3_02.jsonl")
    ai = load(ai_dir / "ai_review_draft.jsonl")
    blank = load(ai_dir / "human_review_blank.jsonl")
    vm = json.loads((ai_dir / "verification_manifest.json").read_text(encoding="utf-8"))
    ontology = (root / "config/ontology.yaml").read_text(encoding="utf-8")
    relations = set(re.findall(r"^  ([a-zA-Z_]+):$", ontology, re.M)) - {"logged_empirical_gaps_for_future_minor_revisions"}
    problems: Counter = Counter()
    decisions: Counter = Counter()
    spans = 0
    for a, b in zip(ai, batch, strict=True):
        raw = (ws / a["body_file"]).read_bytes()
        text = raw.decode("utf-8")
        if sha(raw) != b["body_text_sha256"] or a["body_variant_id"] != b["body_variant_id"]:
            problems["body_identity"] += 1
        p = a["proposal"]
        decisions[p["filter_decision"]] += 1
        for s in a["spans"]:
            spans += 1
            segment = text[s["start"]:s["end"]]
            problems["span_text"] += segment != s["text"]
            problems["span_not_unique"] += text.count(s["text"]) != 1
            problems["span_sha"] += sha(segment.encode("utf-8")) != s["text_sha256"]
        problems["relation_not_in_ontology"] += sum(c["relation_id"] not in relations for c in p["candidate_relations"])
    return {
        "output_hashes_match_manifest": all(sha((ai_dir / f).read_bytes()) == h for f, h in vm["output_file_sha256"].items()),
        "input_hashes_match_manifest": all(sha((root / f).read_bytes()) == h for f, h in vm["input_file_sha256"].items()),
        "order_equals_batch": [r["body_variant_id"] for r in ai] == [r["body_variant_id"] for r in batch] == [r["body_variant_id"] for r in blank],
        "spans": spans,
        "problems": {k: v for k, v in problems.items() if v},
        "decisions": dict(decisions),
        "blank_forms_empty": all(all(v in (None, []) for v in r["human_review"].values()) for r in blank),
        "blank_form_keys": sorted(blank[0]["human_review"]),
        "reviewer_types": dict(Counter(a["review_provenance"]["reviewer_type"] for a in ai)),
    }


def main() -> None:
    root = Path(sys.argv[1]).resolve()
    ws = root / "outputs/m1_s44_parser_v3_preexec_01/workspace"
    result = {"handoff": check_handoff(root, ws), "ai_review": check_ai_review(root, ws), "network_requests": 0}
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
