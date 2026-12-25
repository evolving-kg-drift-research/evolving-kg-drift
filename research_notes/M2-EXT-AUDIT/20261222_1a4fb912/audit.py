"""Read-only input checks. Run from repository root, without Python caches."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = Path("outputs/m2_ext_audit") / ROOT.name
P = Path("outputs/m2_structure_20261222")
E = Path("outputs/ext_20261221_v1")
B = Path("outputs/b1_dev_screen_20261215_v1")
EXT = ("WN18RR", "FACT", "RELATION")
INT = ("T01", "T02", "T05")
NEG = ("random", "degree")
HEAD = "cf061293b92d2b5525f9273a83cc3cfa8afa4aaf"
SEEDS = [13, 37, 101]
M = "55af53bd31d64c59fe264fc57c2ef944aeb280bcb886765392b47ed69f0a0559"
if not __debug__:
    raise RuntimeError("Assertions required")


def guard(p):
    p = Path(p)
    assert ".." not in p.parts and not re.search(r"T07(?!\d)|locked_test|D6-D10", str(p), re.I)
    for q in [p, *p.parents]:
        assert not q.is_symlink() and not (q.exists() and getattr(q.stat(), "st_file_attributes", 0) & 1024)
    return p


def digest(p):
    with guard(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def hj(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def get(p):
    return json.loads(guard(p).read_bytes())


def put(p, value):
    guard(p).parent.mkdir(exist_ok=True, parents=True)
    with p.open("x", encoding="utf8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, allow_nan=False)
        f.write("\n")


def verify():
    assert subprocess.check_output(["git", "--no-optional-locks", "rev-parse", "HEAD"]).decode().strip() == HEAD
    hashes = {}

    def check(path, expected):
        assert digest(path) == expected, path
        hashes[path.as_posix()] = expected

    check(P / "manifest.json", M)
    m = get(P / "manifest.json")
    assert m["git_commit"] == HEAD and m["seed"] == SEEDS and not m["certification"]
    check(Path("reports/M2-EXT-P1-P2-20261222.md"), m["output_hash"])
    check(P / "reproduction.json", m["config_hash"])
    for k in [B / "manifest.json", E / "e3/registration.json"] + [
        E / d / "manifest.json" for d in ["e1", "e3", "diagnostics_20261222", "analysis_e3"]
    ] + [Path("outputs/m2_b51_a1_screening_20261213") / f for f in ["manifest.json", "neg_control_blocks.csv"]]:
        check(k, m["inputs"][str(k).replace("/", "\\")])
    reg = get(E / "e3/registration.json")
    pin = digest(E / "e3/registration.json")
    assert hj(reg["config"]) == m["e3_config"] == reg["inputs"]["config_hash"]
    assert reg["config"]["seeds"] == SEEDS and reg["config"] == get(E / "e3/manifest.json")["config"]
    bm = get(B / "manifest.json")
    assert bm["config"]["seeds"] == SEEDS and bm["config"]["columns"] == ["delta", "r", "sed_plus", "q95", "flag"]
    check(Path("src/drift/crossfit.py"), reg["config"]["code"]["src/drift/crossfit.py"])
    for key in ["engine", "prepare", "external", "execute"]:
        path = Path("research_notes/M2-EXT-20261221") / (key + ".py")
        check(path, reg["config"]["code"][path.as_posix()])
    a1 = Path("research_notes/M2-B5-20261213/measurement/run_a1_screening.py")
    check(a1, reg["config"]["code"][a1.as_posix()])
    drift = dict(path=a1.as_posix(), current=digest(a1), b1_pin=bm["inputs"]["code"][a1.as_posix()])
    for ds in (*INT, "T03", "T06"):
        check(Path("outputs/m1_prod_dryrun_20261210/snapshots") / ds / "snapshot_edges.parquet",
              bm["inputs"]["snapshot_files"][ds])
    check(E / "archives/WN18RR.tar.gz", "1eb9152f804c140d163462c0d49f65e5a0b30ab5fbb375c5e3353c11a6249060")
    check(E / "archives/dataset.zip", "9c77b3f021d2b9c6f8138ee38aed3a4ac5f698a2eaf6ccae151f9d35b33b36c2")
    for directory, pattern, count in [
        (P, r"(?:(?:FACT|RELATION|WN18RR|T0[125]_(?:degree|random)_[AB])\.npy|comparison\.csv|(?:checked|degree_matched|p1|p2|positive|reproduction|target_groups)\.json)", 23),
        (E / "e1", r"(?:(?:FACT|RELATION|WN18RR)/(?:edges.parquet|entities.json|relations.json|snapshot.json)|catalog.json|registration.json)", 14),
        (E / "diagnostics_20261222", r"(?:FACT|RELATION|WN18RR)\.npy", 3),
        (E / "analysis_e3", r"(?:(?:FACT|RELATION|WN18RR)_\d+_(?:retrain|(?:iv_)?(?:random|degree))|rows|summary)\.json", 242),
        (E / "e3", r"(?:(?:FACT|RELATION|WN18RR)-[01][02468]_(?:base|growth)-0\.(?:json|npz|receipt)|registration.json)", 145),
        (B, r"(?:T0[125]_(?:random|degree)_[AB]_\d{1,2}\.(?:json|npz)|blocks.json|header.json|summary.json)", 387),
    ]:
        inventory = get(directory / "manifest.json")["artifacts"]["hashes"]
        selected = [k for k in inventory if re.fullmatch(pattern, k)]
        assert len(selected) == count
        for key in selected:
            check(directory / key, inventory[key])
            if not key.endswith(".npz"):
                continue
            meta = get((directory / key).with_suffix(".json"))
            assert meta["sha256"] == inventory[key]
            if directory == B:
                assert meta["config_hash"] == bm["inputs"]["config_hash"]
            else:
                ds, label, _ = key.split("-")
                assert meta["binding"] == hj([pin, ds, label, 0])
        print(directory, count, flush=True)
    put(OUT / "verified.json", dict(hashes=hashes, drift=drift, git_commit=HEAD, dirty_state=True,
        seed=SEEDS, config_hash=m["config_hash"], scope="stored Dev observations, no historical training replay",
        excluded=["aggregate M1 manifest", "non-authorized source dependencies", "B1 training replay"]))


if __name__ == "__main__":
    verify()
