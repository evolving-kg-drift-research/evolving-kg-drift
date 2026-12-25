"""Independent arithmetic and leakage checks. Export compact review tables."""
from __future__ import annotations

import csv
import itertools

import numpy as np

from audit import EXT, NEG, OUT, digest, get
from measure import ARMS, graph
from pilot import LOCK, SPLITS, identity, ratios, roles, scores, split, train


def fixtures():
    assert digest(LOCK) == "56539eb07dd9b657d0eed38bece1e23ba563b7a96e03a8d459c3233fdca82701"
    assert get(LOCK) == dict(**identity(), split_sha=digest(SPLITS))
    assert get(SPLITS) == split()
    x = np.arange(1200.).reshape(400, 3)
    y = np.full((12, 400), 0.12)
    role = np.repeat([0, 1, 2], [200, 100, 100])
    q, meta = train(x, y, role)
    assert meta["order"] == 381
    np.testing.assert_allclose(q, 0.12)
    y[:8, role != 0] = np.nan
    y[8:, role != 1] = np.nan
    np.testing.assert_array_equal(q, train(x, y, role)[0])
    for arr in ([0, 1], [-1, 0, 1], [2, 4]):
        neg, pos = np.array(arr), np.array([0, 1])
        actual = ratios(scores(neg, pos))[0]
        expected = np.mean([(int(a > b)+int(a >= b))/2 for a, b in itertools.product(pos, neg)])
        assert actual[2] == expected
    assert np.isnan(ratios(scores(np.array([0]), np.array([])))[0, 1:3]).all()


def export(name, rows):
    with (OUT/name).open("x", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def review():
    fixtures()
    p25, pilot = get(OUT/"p25.json"), get(OUT/"pilot.json")
    assert pilot["lock"] == digest(LOCK)
    mse, controls, results = [], [], []
    for k, arm in itertools.product(p25["mse"], ARMS):
        a = p25["mse"][k][arm]
        assert abs(np.mean(a["blocks"])-a["mean_block_mse"]["value"]) < 1e-12
        assert a["mean_target"]["value"] <= a["mean_block_mse"]["value"]+1e-12
        for target in ("mean_target", "mean_block_mse"):
            stat = a[target]
            assert abs(stat["value"]-p25["mse"][k]["D"][target]["value"]-stat["delta_vs_D"]) < 1e-12
            mse.append(dict(channel=k, arm=arm, estimand=target, mse=stat["value"], low=stat["ci95"][0],
                            high=stat["ci95"][1], difference=stat["delta_vs_D"],
                            paired_low=stat["paired_ci95"][0], paired_high=stat["paired_ci95"][1]))
    for k, groups in p25["negative"].items():
        assert sum(groups[g]["trials"] for g in ("one", "multi")) == groups["all"]["trials"]
        for label, row in groups.items():
            if "hits" in row:
                assert sum(row["counts"]) == row["hits"] and abs(row["hits"]/row["trials"]-row["fpr"]) < 1e-12
            lo, hi = row.get("block_ci95", [None, None])
            q = row.get("pooled", [None]*4)
            controls.append(dict(channel=k, group=label, ids=row["ids"], trials=row["trials"], hits=row.get("hits"),
                                 FPR=row.get("fpr"), low=lo, high=hi, small=row["small"], rare99=row["rare_q99"],
                                 Q50=q[0], Q90=q[1], Q95=q[2], Q99=q[3]))
    for ds in EXT:
        n = int((roles(graph(ds)["token"]) == 2).sum())
        for family, arm in itertools.product(NEG, ARMS):
            groups = pilot["results"][ds][family+"/"+arm]["groups"]
            assert groups["all"]["negatives"] == 4*n
            for field in ("fp", "tp", "positives", "negatives"):
                assert sum(groups[g][field] for g in ("one", "multi")) == groups["all"][field]
                assert sum(groups[g][field] for g in ("0-2", "3-5", "6+")) == groups["all"][field]
            for label, row in groups.items():
                assert row["positives"] == pilot["results"][ds][family+"/D"]["groups"][label]["positives"]
                record = dict(dataset=ds, family=family, arm=arm, group=label)
                for key in ("fp", "negatives", "tp", "positives", "ids_negative", "ids_positive", "small"):
                    record[key] = row[key]
                totals = np.sum(row["block_counts"], axis=0)
                for i, metric in enumerate(("fpr", "sensitivity", "auroc", "pinball")):
                    v = row[metric]["value"]
                    if totals[2*i+1]:
                        assert abs(v-totals[2*i]/totals[2*i+1]) < 1e-12
                    else:
                        assert v is None
                    record[metric] = v
                    record[metric+"_diff_D"] = row[metric]["diff_D"]
                    record[metric+"_min"], record[metric+"_max"] = row[metric]["block_range"] or [None, None]
                results.append(record)
    print(len(mse), len(controls), len(results))
    assert (len(mse), len(controls), len(results)) == (288, 972, 648)
    export("absolute_mse.csv", mse)
    export("negative.csv", controls)
    export("evaluation.csv", results)


if __name__ == "__main__":
    review()
