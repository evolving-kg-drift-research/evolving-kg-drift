"""Verify paused E3, resume in a separate local directory, and publish only new files."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
from execute import (
    OUT,
    binding,
    catalog,
    now,
    payload_hash,
    run,
    sources,
    validate_manifest,
)
from external import a, dump, read_checkpoint, require, sha
from evaluate import analyze

PIN = "2dbe01e3ab199f443be22324829facef0c6fbedbf0439487debff1ed27509e8c"
BASE = OUT / "e3"
DEST = Path.home() / "evolving-kg-drift-e3" / PIN[:12] / "e3"


def verify_pause() -> None:
    reg = json.loads((BASE / "registration.json").read_bytes())
    require(
        sha(BASE / "registration.json") == PIN and reg["config"]["code"] == sources(),
        "pin/code",
    )
    validate_manifest(OUT / "e1")
    data = catalog()
    seen: set[str] = set()
    files = {"registration.json"}
    for ds, blocks in (("WN18RR", 16), ("FACT", 8)):
        info = data["snapshots"][ds]
        for b in range(0, blocks, 2):
            for arm in ("base", "growth"):
                label = f"{b:02}_{arm}"
                stem = BASE / f"{ds}-{label}-0"
                receipt = json.loads(stem.with_suffix(".receipt").read_bytes())
                require(
                    sha(stem.with_suffix(".json")) == receipt["checkpoint"], "metadata"
                )
                arrays = read_checkpoint(stem, binding(PIN, ds, label, 0))
                require(payload_hash(arrays) == receipt["payload"], "payload")
                n = 12 if arm == "base" else 24
                v, e = info["entities"], info["edges"]
                if n == 24:
                    v += (v + 9) // 10
                    e += (e + 9) // 10
                require(
                    len(arrays) == 3 * n
                    and sum(x["models"] for x in receipt["stats"]) == n,
                    "inventory",
                )
                for k, shape in (
                    ("e", (v, 64)),
                    ("r", (info["relations"], 64)),
                    ("loss", (400,)),
                ):
                    for i in range(n):
                        arr = arrays[f"{k}_{i}"]
                        require(
                            arr.shape == shape
                            and arr.dtype == np.float64
                            and np.isfinite(arr).all(),
                            "invalid array",
                        )
                del arrays, arr
                for x in receipt["stats"]:
                    require(
                        x["epochs"] == 400
                        and x["edges"] == e
                        and len(x["schedules"]) == x["models"]
                        and x["max_launch_s"] < 1.5,
                        "stats",
                    )
                    seen.update(x["schedules"])
                for j in (b, b + 1):
                    targets = receipt["targets"][str(j)]
                    require(
                        {k: a.sha256_json(t) for k, t in targets.items()}
                        == data["checks"][f"ext-v1|E3|{ds}|{j}"]["targets"],
                        "targets",
                    )
                files.update(stem.name + ext for ext in (".npz", ".json", ".receipt"))
                print("verified", stem.name, n, flush=True)
    require(
        len(seen) == 432 and files == {f.name for f in BASE.iterdir()},
        "unexpected paused state",
    )
    print("verified 432 models, 1296 arrays, 24 receipts", now(), flush=True)


def copy_verified(src: Path, dest: Path) -> None:
    if not dest.exists():
        with src.open("rb") as f, dest.open("xb") as g:
            shutil.copyfileobj(f, g, 1024**2)
    require(sha(src) == sha(dest), "copy mismatch: " + dest.name)


def resume() -> None:
    review = OUT / "e2/e2_review.json"
    reg = json.loads((BASE / "registration.json").read_bytes())
    scorer = Path(__file__).with_name("evaluate.py")
    digest = json.loads(review.read_bytes())["score_code"]
    require(
        sha(review) == reg["config"]["review"]
        and sha(scorer) == digest
        and reg["stage"] == "E3",
        "review",
    )
    verify_pause()
    DEST.mkdir(parents=True, exist_ok=False)
    for f in BASE.iterdir():
        copy_verified(f, DEST / f.name)
    dump(
        DEST.parent / "resume.json",
        dict(
            started=now(),
            source=str(BASE),
            destination=str(DEST),
            pin=PIN,
            runner=sha(Path(__file__)),
            prior_models=432,
        ),
    )
    print("resuming", DEST, now(), flush=True)
    run(DEST, PIN)
    validate_manifest(DEST)
    require(
        len(list(DEST.glob("*.receipt"))) == 48 and sha(scorer) == digest,
        "inventory or scorer",
    )
    for f in sorted(DEST.iterdir(), key=lambda x: x.name == "manifest.json"):
        copy_verified(f, BASE / f.name)
    validate_manifest(BASE)
    result = OUT / "analysis_e3"
    analyze(BASE, result, PIN)
    validate_manifest(result)
    summary = json.loads((result / "summary.json").read_bytes())
    require(sum(summary["counts"].values()) == 57, "cells")
    dump(
        OUT / "e3_status.json",
        dict(
            stage="E3",
            finished=now(),
            models=864,
            counts=summary["counts"],
            summary_sha256=sha(result / "summary.json"),
            manifest=sha(result / "manifest.json"),
            certification=False,
        ),
    )
    print("E3 scored", now(), summary["counts"], flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["verify"]:
        verify_pause()
    elif sys.argv[1:] == ["resume", PIN]:
        resume()
    else:
        raise SystemExit("Use verify or resume with the original registration pin")
