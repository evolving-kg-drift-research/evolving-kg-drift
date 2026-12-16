"""Independent readback of the two review artifacts. Does not import project runners."""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/"outputs"
BASE = OUT/"m1_prod_dryrun_20261210"
M1 = OUT/"m1_s49_round02a_recheck_20261213"
M2 = OUT/"m2_b51_preflight_20261213"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lines(path: Path) -> list[dict]:
    return [json.loads(s) for s in path.read_bytes().splitlines()]


def manifest(folder: Path, digest: str) -> dict:
    p = folder/"manifest.json"
    require(sha(p) == digest, "Wrong run")
    data = json.loads(p.read_bytes())
    require(data["access"]["state"] == "dev" and data["scientific_certification"] is False, "Scope")
    for root, hashes in ((ROOT, data["code"]), (folder, data["artifacts"]["hashes"])):
        for name, expected in hashes.items():
            require(sha(root/name) == expected, name)
    return data["inputs"]


def review() -> None:
    files = manifest(M1, "a2b3c2689764ca261871cfbe6724a88f7325ce284bff208d07146d6383dc056a")["files"]
    for name, digest in files.items():
        require(sha(ROOT/name) == digest, name)
    rows = lines(M1/"checks.jsonl")
    proposals = lines(ROOT/"docs/audit/S49-ROUND02A-20261212/proposals.jsonl")
    with (OUT/"m1_s49_b5_triage_20261213/queue.csv").open(encoding="utf8") as f:
        pending = list(csv.DictReader(f))
    by_id = {r["claim_id"]: r for r in pending if r["group"] == "02A"}
    require(len(rows) == len(proposals) == len(by_id) == 30 and len(pending) == 1073, "Count")
    require({r["claim_id"] for r in rows} == set(by_id) and len({r["article"] for r in rows}) == 21, "Keys")
    for row, p in zip(rows, proposals):
        key = row["claim_id"]
        require(row["case_id"] == by_id[key]["case_id"] == p["case_id"] and key == p["claim_id"]
                and row["original_sha256"] == by_id[key]["claim_sha256"] == p["r2"]["claim_sha256"], key)
        require(row["applied"] is False and row["status"] == "PENDING_HUMAN_REVIEW", key)
        raw = OUT/"m1_s45_expansion_full_20261208/workspace/body_blobs"/(row["body_sha256"]+".txt")
        body = raw.read_text(encoding="utf8")
        snippet = body[row["start"]:row["end"]]
        require(hashlib.sha256(body.encode()).hexdigest() == row["body_sha256"] and
                snippet == p["excerpt"]["text"] and body.count(snippet) == 1 and
                hashlib.sha256(snippet.encode()).hexdigest() == row["excerpt_sha256"], "Span")
        if row["excerpt_role"] == "CONTEXT_ONLY":
            require("proposed_q7" not in row and row["suggested"] == p["recommendation"], key)
        else:
            require(row["proposed_q7"][:3] == ["ASSERTED", False, False], "Q7")
    print("M1 21 bodies and 30 claims, no dispositions applied")


def measurement() -> None:
    m = manifest(M2, "ef74303ce3ce11b49c6e5d089036ff85b835133ddca77d1bf0c717d7a85896a0")
    require(sha(BASE/"stage_4_10_to_4_18_manifest.json") == m["data_hash"], "Parent")
    require(set(m["files"]) == {"T01", "T02", "T03", "T05", "T06"}, "Scope")
    data = json.loads((M2/"feasibility.json").read_bytes())
    require([r["pair"] for r in data["transitions"]] == [["T01", "T02"], ["T02", "T03"], ["T05", "T06"]], "Pairs")
    for r in data["transitions"]:
        a, b = r["pair"]
        left, right = (BASE/"snapshots"/sid/"snapshot_edges.parquet" for sid in (a, b))
        require(sha(left) == m["files"][a] and sha(right) == m["files"][b], "Versions")
        src = pq.read_table(left, columns=["subject_id", "object_id", "relation_id"]).to_pydict()
        degree = Counter(src["subject_id"]+src["object_id"])
        delta = Counter(pq.read_table(right, columns=["relation_id"]).to_pydict()["relation_id"])
        delta.subtract(src["relation_id"])
        require(dict(delta) == r["by_relation"] and sum(delta.values()) == r["new_edges"], "Totals")
        require([s["n"] for s in r["strata"]] == [sum(lo <= d <= hi for d in degree.values())
                for lo, hi in [(0, 2), (3, 5), (6, max(degree.values()))]], "Strata")
        require(r["count_bounds"] and len({v["sha256"] for v in r["witnesses"]}) == 8, "Witnesses")
    z = 1.95996398454
    fits = []
    for n in range(1, 157):
        for k in range(1, n):
            p = k/n
            center = (p+z*z/(2*n))/(1+z*z/n)
            half = z*(p*(1-p)/n+z*z/(4*n*n))**.5/(1+z*z/n)
            if center-half >= .02 and center+half <= .09:
                fits.append((n, k))
    require(fits == [(data["iid_wilson_min"], data["iid_wilson_hits"][0])] == [(156, 7)], "Wilson")
    print("M2 three pairs, 24 witness hashes, Wilson feasibility only")


if __name__ == "__main__":
    review()
    measurement()
