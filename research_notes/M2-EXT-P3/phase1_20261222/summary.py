"""Compact result sheet for review, generated directly from the detailed exports."""

from __future__ import annotations

import csv

from core import ARMS, LABELS
from locks import DATA, OUT, read
from scores import SCALES


def load(ds: str) -> list:
    scores = read(OUT / f"{ds}_scores.json")
    diag = read(OUT / f"{ds}_diagnostics.json")
    rel = read(OUT / f"{ds}_relations.json")
    pairs = read(OUT / f"{ds}_pairs_v2.json")
    rows = []
    print(ds, "clusters", pairs["cluster"], scores["cluster"])
    print("vif", diag["design"]["summary"]["vif"])
    for fam, arms in scores["families"].items():
        for b in ("all", *LABELS):
            u = diag["adjustments"][fam]["DNR"][b]
            cell = arms["DNR"]["cells"][b]
            margin = cell["margin_add"]
            m = margin["auroc"]
            ci = m["diff_uncertainty"]
            row = dict(
                dataset=ds,
                family=fam,
                bucket=b,
                pos=margin["positives"],
                positive_clusters=margin["positive_clusters"],
                raw=cell["raw"]["auroc"]["value"],
            )
            for arm in ARMS:
                for scale in SCALES[1:]:
                    row[arm + "_" + scale] = arms[arm]["cells"][b][scale]["auroc"][
                        "value"
                    ]
            for key in SCALES[1:]:
                row["diff_" + key] = cell[key]["auroc"]["diff_D"]
            row.update(
                diff_abs=u["diff_abs"],
                label_s=u["label"]["spearman"],
                label_k=u["label"]["kendall"],
                label_partial=u["label"]["partial"],
                amplitude_partial=u["amplitude"]["partial"],
                block_ci=ci["block"]["ci95"],
                ego_ci=ci["ego"]["ci95"],
                ego_defined=ci["ego"]["n_defined"],
                max_se=ci["max_se"],
                loo=m["diff_loo"],
                fpr=margin["fpr"]["value"],
                sensitivity=margin["sensitivity"]["value"],
                pinball=margin["pinball"]["value"],
            )
            rows.append(row)
            print(
                fam,
                b,
                " ".join(
                    f"{row[k]:+.5f}"
                    for k in (
                        "diff_abs",
                        "diff_margin_add",
                        "diff_margin_std",
                        "diff_mad",
                    )
                ),
                row["positive_clusters"],
                row["ego_defined"],
            )
            if b == "all":
                print("all", u["label"], u["amplitude"], m["diff_loo"], ci)
    print("reciprocal", rel["reciprocal_pairs"], "fold_cut", rel["fold_cut"])
    for fam, h in rel["channels"].items():
        v = h["groups"]["6+/one"]
        pair = pairs["channels"][fam]["contrast_edge"]
        print(
            fam,
            "edge",
            pair["pearson"],
            pair["block"]["ci95"],
            "rho",
            v["D"]["shift"],
            v["D"]["spearman_ci"],
            "multi",
            h["groups"]["6+/multi"]["D"]["shift"]["spearman"],
        )
    return rows


if __name__ == "__main__":
    rows = [r for ds in DATA for r in load(ds)]
    with (OUT / "summary.csv").open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
