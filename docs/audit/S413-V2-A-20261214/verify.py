"""Independent read-only D19 closeout check, run with Python 3.10+."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import variance

ROOT = Path(__file__).resolve().parents[3]
PACK = ROOT / "outputs/m1_s413_v2_blind_20261214"
OUT = ROOT / "outputs/m1_s413_v2_result_20261214"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify() -> None:
    if not __debug__:
        raise RuntimeError("Enable assertions")
    lines = (ROOT / "decisions/decision_log.jsonl").read_bytes().splitlines(True)
    lock = json.loads(lines[103])
    receipt = json.loads((PACK / "receipt.json").read_bytes())
    assert sha((PACK / "frame_manifest.json").read_bytes()) == lock["frame_sha256"]
    assert sha((PACK / "sample.json").read_bytes()) == receipt["sample_file_sha256"]
    sample = json.loads((PACK / "sample.json").read_bytes())
    assert (
        sha(
            json.dumps(
                sample, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode()
        )
        == receipt["sample_sha256"]
    )
    ids = {x["fact_version_id"]: i for i, x in enumerate(sample, 1)}
    raw = (OUT / "s413_v2_a_86_R01.jsonl").read_bytes()
    chain = (OUT / "s413_v2_a_90_adjudicated.jsonl").read_bytes()
    assert (
        sha(raw) == "afa72f2b0e83c6eca90dd9ae3136044af56fbc67897371b5631b7012b350381a"
    )
    assert chain.startswith(raw) and len(chain.splitlines()) == 90
    adj = json.loads((OUT / "s413_09_g07_adjudication.json").read_bytes())
    assert adj["severity"] == "MEDIUM" and len(adj["events"]) == 4
    prev = None
    labels: dict[int, str] = {}
    last = datetime.fromisoformat(lock["recorded_at_real"])
    for n, line in enumerate(chain.splitlines(), 1):
        entry = json.loads(line)
        p = json.loads(entry["payload"])
        assert p["previous"] == prev and p["sequence"] == n and p["reason"].strip()
        prev = sha(entry["payload"].encode())
        assert prev == entry["sha256"] and p["sample"] == receipt["sample_sha256"]
        stamp = datetime.fromisoformat(p["time"].replace("Z", "+00:00"))
        assert stamp >= last
        last = stamp
        i = ids[p["fact_version_id"]]
        assert all(p[k] == sample[i - 1][k] for k in ("claim_id", "quote_sha256"))
        if n <= 86:
            assert p["reviewer"] == "R01" and i not in labels
        else:
            event = adj["events"][n - 87]
            assert event["sha256"] == prev and all(event[k] == v for k, v in p.items())
            assert i == [9, 17, 41, 56][n - 87] and labels[i] == "SUPPORTED"
            assert p["reviewer"] == "project_owner_adjudication"
            assert p["action"] == (
                "SUPPORTED" if i == 9 else "WRONG_STAGE_OR_NON_ACTIVE"
            )
        labels[i] = p["action"]
    verdict = json.loads((OUT / "s413_v2_verdict.json").read_bytes())
    assert verdict["adjudicated_sha256"] == sha(chain) and verdict["chain_tip"] == prev
    assert (
        Counter(labels.values()) == verdict["label_counts"] and "REVIEW" not in labels
    )
    with (OUT / "s413_v2_error_taxonomy.csv").open(
        encoding="utf8", newline=""
    ) as stream:
        assert [
            (int(x["item_index"]), x["action"]) for x in csv.DictReader(stream)
        ] == sorted((i, y) for i, y in labels.items() if y != "SUPPORTED")
    strata: dict[str, list[int]] = defaultdict(list)
    for i, x in enumerate(sample, 1):
        strata[x["relation"]].append(int(labels[i] == "SUPPORTED"))
    assert {h: len(y) for h, y in strata.items()} == lock["allocation"]
    ht = var = 0.0
    for h, values in strata.items():
        size = lock["frame_counts"][h]
        rate = sum(values) / len(values)
        assert rate >= 0.60 and rate == verdict["per_relation"][h]["precision"]
        ht += rate * size / 7052
        var += (size / 7052) ** 2 * (1 / len(values) - 1 / size) * variance(values)
    assert abs(ht - verdict["horvitz_thompson_precision"]) < 1e-12 and ht >= 0.8
    assert abs(var**0.5 - verdict["se_fpc"]) < 1e-12
    assert len(labels) == 86
    assert (
        Counter(labels.values())["SUPPORTED"] / 86
        == verdict["unweighted_precision"]
        >= 0.75
    )
    assert verdict["status"] == "PASS"
    if len(lines) > 104:
        decision = json.loads(lines[104])
        assert (
            decision["decision_id"] == verdict["decision_id"]
            and decision["status"] == "PASS"
        )
        assert decision["prior_log_sha256"] == sha(b"".join(lines[:104]))
        data = (OUT / "manifest.json").read_bytes()
        assert sha(data) == decision["manifest_sha256"]
        manifest = json.loads(data)
        for name, digest in manifest["artifacts"]["hashes"].items():
            assert sha((OUT / name).read_bytes()) == digest
        for name, digest in manifest["inputs"]["files"].items():
            assert sha((ROOT / name).read_bytes()) == digest
        assert (
            sha(Path(__file__).with_name("VERDICT.md").read_bytes())
            == decision["report_sha256"]
        )
    print(f"D19 verified: {len(labels)} items, HT={ht:.9f}, records={n}")


if __name__ == "__main__":
    verify()
