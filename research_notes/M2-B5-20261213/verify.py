"""Read the B5.3 screen and M1 planning inventory without importing either runner."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = json.loads((HERE/"design.json").read_bytes())
B3 = ROOT/"outputs/m2_b3_20261213/inference"


def require(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p: Path) -> list[dict]:
    with p.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def manifest(folder: Path) -> dict:
    m = json.loads((folder/"manifest.json").read_bytes())
    require(not m["scientific_certification"] and m["access"]["state"] == "dev", "Scope")
    require(bool(m["git"]["commit"]) and isinstance(m["git"]["dirty_state"], bool), "Provenance")
    for k, h in m["artifacts"]["hashes"].items():
        require(sha(folder/k) == h, k)
    return m


def verify_screen(folder: Path) -> None:
    require(sha(folder/"manifest.json") == "10cfc97486b2c69ddc22c73e7eddeabbe9d7146da47a1fdcf80f120d331e7def",
            "Recorded screen")
    m = manifest(folder)
    require(m["inputs"]["config_hash"] == sha(HERE/"design.json") and
            sha(HERE/"D6-D10.md") == PLAN["decisions_sha256"], "Plan")
    log = (ROOT/"decisions/decision_log.jsonl").read_bytes().splitlines(keepends=True)
    i, = [j for j, row in enumerate(log) if hashlib.sha256(row.rstrip()).hexdigest() == PLAN["decision_line_sha256"]]
    record = json.loads(log[i])
    require(hashlib.sha256(b"".join(log[:i])).hexdigest() == record["prefix_sha256"]
            and record["sha256"] == PLAN["decisions_sha256"], "Append-only decision")
    require(sha(B3/"manifest.json") == PLAN["parent_manifest"] and
            sha(B3/"incidence.npz") == PLAN["incidence_sha256"] == m["inputs"]["data_hash"], "Incidence")
    with np.load(B3/"incidence.npz") as raw:
        require(set(raw.files) == {"query", "time", "head"} and len(raw["query"]) == 23492, "Input")
    for k, h in m["code"].items():
        require(sha(ROOT/k) == h, k)
    with np.load(folder/"screen.npz") as data:
        test, coef, diag = (data[k] for k in ("tests", "coef", "measures"))
    require(test.shape == (1000, 9, 5, 2, 2, 8) and coef.shape == test.shape[:4]
            and diag.shape == (1000, 9, 3), "Shape")
    require(np.isfinite(coef).all() and np.isfinite(diag).all() and
            np.all(np.isin(test, [0., 1.]) | np.isnan(test)), "Support")
    np.testing.assert_allclose(coef[:, :, 1]-coef[:, :, 2], coef[:, :, 3], atol=1e-12)
    np.testing.assert_array_equal(test[:, :, :, 0, 0], test[:, :, :, 0, 1])
    np.testing.assert_array_equal(test[:, :, 2, :, 0], test[:, :, 2, :, 1])
    methods = ["cv3j", "im3", "im4", "webb", "fb1", "dwb1", "fb2", "dwb2"]
    require(m["methods"] == methods, "Methods")
    rows = read(folder/"summary.csv")
    seen = set()
    for r in rows:
        j = PLAN["scenarios"].index(r["scenario"])
        a = PLAN["pairs"].index(r["pair"])
        e = PLAN["effects"].index(float(r["effect"]))
        k = methods.index(r["method"])
        seen.add((j, a, e, k))
        cell = test[:, j, a, e, :, k]
        use = cell[np.isfinite(cell).all(axis=1)]
        require(len(use) == int(r["n"]) == 1000-int(r["missing"]) and len(use) > 1, "Denominator")
        expected = [np.mean(coef[:, j, a, e]), np.sum(use[:, 0])/len(use),
                    np.std(use[:, 0], ddof=1)/np.sqrt(len(use)), np.mean(1-use[:, 1]), *np.mean(diag[:, j], axis=0)]
        fields = ["mean_beta", "reject", "mcse", "cover_reference", "rho", "top4", "spread"]
        np.testing.assert_allclose(expected, [float(r[key]) for key in fields], rtol=0, atol=1e-12)
    require(len(seen) == len(rows) == 720, "Cell coverage")
    print("B5.3 Dev readback passed. 1000 blocks, 720 cells, missing =", sum(int(r["missing"]) for r in rows))


def verify_queue(folder: Path) -> None:
    require(sha(folder/"manifest.json") == "8815e58a98af4c58a27096bbfb813291cc566f67bfd61943e5e8251165dcde8f",
            "Recorded inventory")
    m = manifest(folder)
    cfg = m["config"]
    require(sha(ROOT/"docs/audit/S49-B5-TRIAGE-20261213/triage.py") == cfg["code"] and
            hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest() == m["inputs"]["config_hash"], "Code")
    claims = ROOT/"outputs/m1_s49_a1_audit_20261212_r2/claims.jsonl"
    proposals = ROOT/"docs/audit/S49-ROUND02A-20261212/proposals.jsonl"
    require(sha(claims) == m["inputs"]["data_hash"] and sha(proposals) == m["inputs"]["round02a"], "Queue inputs")
    original = [json.loads(s) for s in claims.read_bytes().splitlines()]
    flags = {r["claim_id"]: r for r in original if r["disposition"] == "REVIEW_REQUIRED"}
    rows = read(folder/"queue.csv")
    require(len(rows) == len(flags) == 1073 and {r["claim_id"] for r in rows} == set(flags), "Claim coverage")
    ids = {json.loads(s)["claim_id"] for s in proposals.read_bytes().splitlines()}
    require(ids == {r["claim_id"] for r in rows if r["group"] == "02A"} and len(ids) == 30, "Pending 02A")
    for r in rows:
        old = flags[r["claim_id"]]
        require(old["disposition"] == r["disposition"] and old["body_variant_id"] == r["article"]
                and old["claim_sha256"] == r["claim_sha256"] and old["ordinal"] == int(r["ordinal"])
                and sorted(old["reasons"]) == r["reasons"].split("|"), "Claim binding")
    require(len({r["article"] for r in rows}) == 692, "Articles")
    for group in {r["group"] for r in rows}:
        subset = [r for r in rows if r["group"] == group]
        chosen = {r["article"] for r in subset if int(r["review_sample"])}
        require(len(chosen) == (59 if group in ("both", "loop", "domain") else
                                len({r["article"] for r in subset})), "Review sample")
        require(all((r["article"] in chosen) == bool(int(r["review_sample"])) for r in subset), "Split article")
    print("M1 planning readback passed. 1073 pending, 692 articles, 30 in 02A.")


if __name__ == "__main__":
    verify_queue(Path(sys.argv[2]))
    verify_screen(Path(sys.argv[1]))
