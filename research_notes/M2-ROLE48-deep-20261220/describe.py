"""Post hoc descriptive summaries only. Never refit, change a cutoff or select a gate."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent


def sha(name: str) -> str:
    return hashlib.sha256((here / name).read_bytes()).hexdigest()


def describe() -> dict:
    base = json.loads((here / "manifest.json").read_bytes())
    for name, h in base["artifacts"]["hashes"].items():
        if sha(name) != h:
            raise ValueError(name)
    f = np.load(here / "reconstructed.npz", allow_pickle=False)
    with (here / "cells_rechecked.csv").open(encoding="utf8") as fp:
        cells = list(csv.DictReader(fp))
    contexts = []
    for g in range(8):
        diag = f["diag" + str(g)][:, 6]
        y = f["hits"][g, :, 6, 3, :]
        high = y[:, 2]
        top = np.argsort(-y[:, 0], kind="stable")[:5]
        contexts.append(
            dict(
                group=g,
                lower_variance=int((diag[:, 2, 1] < diag[:, 0, 1]).sum()),
                top5_high=int(np.sort(high)[-5:].sum()),
                high_in_top5_low=int(high[top].sum()),
                high_total=int(high.sum()),
                ties_at_top5=bool(np.sort(y[:, 0])[-5] == np.sort(y[:, 0])[-6]),
                ratio=float(np.mean(diag[:, 2, 1] / diag[:, 0, 1])),
                loo_tail=diag[:, :, 0].mean(axis=0).tolist(),
            )
        )
    methods = {}
    for name in ("B1", "equal_mass", "QR", "EB", "EB_group"):
        sub = [x for x in cells if x["method"] == name]
        methods[name] = dict(
            point_out=sum(x["point_in"] == "False" for x in sub),
            hub_pass=sum(x["status"] == "INSIDE" and x["bucket"] == "2" for x in sub),
            rotated_hubs=float(
                np.mean([float(x["rotated"]) for x in sub if x["bucket"] == "2"])
            ),
        )
    return dict(
        contexts=contexts,
        methods=methods,
        lower_variance=sum(x["lower_variance"] for x in contexts),
        mean_loo_tail=np.mean([x["loo_tail"] for x in contexts], axis=0).tolist(),
    )


if __name__ == "__main__":
    result = describe()
    target = here / "descriptive.json"
    if sys.argv[1:] == ["--create"]:
        with target.open("x") as fp:
            json.dump(result, fp, indent=2)
    if json.loads(target.read_bytes()) != result:
        raise ValueError("descriptive check")
    print(result["lower_variance"], result["mean_loo_tail"])
