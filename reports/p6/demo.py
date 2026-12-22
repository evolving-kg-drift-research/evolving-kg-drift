"""Replay published internal and E3 Dev results. No training or file generation."""

from __future__ import annotations

import argparse
import json
import runpy
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path
from statistics import mean
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXT = ROOT / "outputs/ext_20261221_v1"
P5 = ROOT / "reports/defense/demo.py"


def require(ok: bool, name: str) -> None:
    if not ok:
        raise ValueError(name)


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def load(path: Path, pin: str) -> dict[str, Any]:
    data = path.read_bytes()
    require(sha256(data).hexdigest() == pin, path.name)
    return json.loads(data)


def same(x: float | None, y: float | None, name: str) -> None:
    require(
        x == y
        or (
            x is not None and y is not None and isclose(x, y, rel_tol=0, abs_tol=1e-10)
        ),
        name,
    )


def replay(rows: list[dict[str, Any]], summary: dict[str, Any], bounds: Any) -> None:
    by_id = {(r["dataset"], r["arm"], r["bucket"], r["block"]): r for r in rows}
    require(len(by_id) == len(rows) == 960, "E3 coverage")
    states: Counter[str] = Counter()
    for ds in ("WN18RR", "FACT", "RELATION"):
        noise = summary["noise"][ds]
        groups = [
            [by_id[ds, "retrain", b, i]["delta"] for i in range(16)] for b in range(3)
        ]
        for b, group in enumerate(groups):
            same(mean(group), noise["means"][b], ds)
        ordered = sum(x > y > z for x, y, z in zip(*groups))
        require(ordered == noise["ordered"], ds)
        diff = [x - y for x, y in zip(groups[0], groups[2])]
        for x, y in zip(
            bounds(diff, None), [noise["difference"], *noise["ci95"]], strict=True
        ):
            same(x, y, ds)
        counts: Counter[str] = Counter()
        for arm in ("retrain", "random", "degree", "iv_random", "iv_degree"):
            tests = [(b, "calibration", 0.02, 0.09) for b in range(3)]
            if arm.startswith("iv_"):
                tests = [(b, "auroc", 0.75, 1.0) for b in range(3)]
                tests.extend(
                    [(-1, "sensitivity", 0.5, 1.0), (2, "sensitivity", 0.3, 1.0)]
                )
            for b, metric, left, right in tests:
                key = f"{ds}/{arm}/{b}/{metric}"
                ref = summary["main"][key]
                part = [by_id[ds, arm, b, i] for i in range(16)]
                auc = metric == "auroc"
                n = None if auc else part[0]["n"]
                require(auc or (n > 0 and all(r["n"] == n for r in part)), key)
                p, lo, hi = bounds([r["auc" if auc else "rate"] for r in part], n)
                for x, field in zip((p, lo, hi), ("mean", "lo", "hi")):
                    same(x, ref[field], key + "/" + field)
                state = "INCONCLUSIVE"
                if lo is not None and hi is not None:
                    if lo >= left and (auc or hi <= right):
                        state = "PASS"
                    elif hi < left or lo > right:
                        state = "CLEAR_FAIL"
                require(ref["state"] == state, key)
                counts[state] += 1
        print(
            f"{ds}: ordered {ordered}/16, low - hub {mean(diff):+.5f}, PASS / CLEAR_FAIL / INCONCLUSIVE",
            counts["PASS"],
            counts["CLEAR_FAIL"],
            counts["INCONCLUSIVE"],
        )
        states.update(counts)
    require(len(summary["main"]) == 57 and states == summary["counts"], "57 cells")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    require(
        digest(P5)
        == "460985aa78e9716c859bd7b616ce4200b6db87d2f3f80337f779d888d82ef5a3",
        "P5",
    )
    require(
        digest(ROOT / "research_notes/M2-B5-20261213/D6-D10.md")
        == "30c86f504f03645b9376b33405bc98944f6cc789878bac084f2eb573191c03fe",
        "D6-D10",
    )
    subprocess.run([sys.executable, "-I", "-B", str(HERE / "check.py")], check=True)
    subprocess.run([sys.executable, "-I", "-B", str(P5), *sys.argv[1:]], check=True)
    bounds = runpy.run_path(str(P5))["bounds"]
    status = load(
        EXT / "e3_status.json",
        "d4e0652b53f3463dc4c9a00676a97a7e01fda1d62fd1f5105d6179ff4e018b20",
    )
    audit = load(
        EXT / "audit_e3_replay.json",
        "b9195660b07b867bce4b93c4d14d9998231e1617fc79cf61ea9d318f83ec8b7f",
    )
    folder = EXT / "analysis_e3"
    manifest = load(folder / "manifest.json", status["manifest"])
    require(
        digest(EXT / "e3/manifest.json")
        == audit["parent"]
        == manifest["analysis"]["parent"],
        "E3 parent",
    )
    hashes = manifest["artifacts"]["hashes"]
    require(
        len(hashes) == 242 and hashes["summary.json"] == status["summary_sha256"],
        "E3 inventory",
    )
    for name, pin in hashes.items():
        require(Path(name).name == name and digest(folder / name) == pin, name)
    summary = load(folder / "summary.json", status["summary_sha256"])
    require(
        status["models"] == 864
        and status["counts"] == summary["counts"]
        and not status["certification"],
        "E3 status",
    )
    rows = json.loads((folder / "rows.json").read_bytes())
    fields = ("dataset", "arm", "bucket", "block")

    def key(r: dict[str, Any]) -> tuple[Any, ...]:
        return tuple(r[k] for k in fields)

    for a, b in zip(sorted(rows, key=key), sorted(audit["rows"], key=key), strict=True):
        require(key(a) == key(b) and a["n"] == b["n"], "E3 row")
        for field in ("rate", "sed2", "delta", "mean_q95", "median_r"):
            same(a[field], b[field], field)
        if a["arm"].startswith("iv_"):
            same(a["auc"], b["auc"], "auc")
            require(a["propagation"] == b["propagation"], "propagation")
    replay(audit["rows"], summary, bounds)
    print(
        "E3 SHA256 242/242, replay 960 rows, 57 decisions. Dev only. G2 pending. G3 uncertified."
    )
    if args.self_test:
        target = "WN18RR/retrain/0/calibration"
        summary["main"][target]["state"] = "CLEAR_FAIL"
        try:
            replay(audit["rows"], summary, bounds)
        except ValueError as exc:
            require(str(exc) == target, str(exc))
            print("SELF-TEST OK. Rejected in-memory edit", exc)
        else:
            raise RuntimeError("Undetected edit")


if __name__ == "__main__":
    main()
