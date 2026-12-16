"""Regression tests for M2 comparison coverage before aggregation."""
from __future__ import annotations

import numpy as np
import pytest

from kge.contract import SnapshotDataset
from src.experiments import prod_m2_m3_m4 as pipeline


def snapshots() -> dict[str, SnapshotDataset]:
    edges = [(f"x{i}", "related", f"x{(i+1) % 80}") for i in range(80)]
    return {sid: SnapshotDataset.create(sid, edges) for sid in ("T01", "T02")}


@pytest.mark.parametrize("bad", ["time", "null", "duplicate", "missing", "nan", "positive"])
def test_bad_comparison_is_never_aggregated(monkeypatch, bad: str) -> None:
    calls = 0

    def fake(x, y, folds, k, **kwargs):
        nonlocal calls
        calls += 1
        dg = [dict(fold=i, valid=True) for i in range(k)]
        d = np.linspace(.1, .8, len(x)) + calls * .001
        if bad == "time" and calls == 2 or bad == "positive" and calls == 29:
            d[:] = np.nan
        if bad == "null" and calls == 5:
            dg[1]["valid"] = False
        if bad == "duplicate" and calls == 1:
            dg[1]["fold"] = 0
        if bad == "missing" and calls == 1:
            dg.pop()
        if bad == "nan" and calls == 2:
            d[0] = np.nan
        return d, dg

    monkeypatch.setattr(pipeline, "crossfit_distances", fake)
    with pytest.raises(ValueError, match="T01->T02"):
        pipeline.run_m2_backbone_and_drift(snapshots(), dimension=8, epochs=1, run_positive_control=bad=="positive")


@pytest.mark.parametrize("args", [{"seeds": (13, 37, 37)}, {"seeds": (13, 37)},
                                  {"pairs": ((13, 37), (13, 37), (37, 101))}, {"k_folds": 4}])
def test_invalid_design_stops_before_training(args: dict) -> None:
    with pytest.raises(ValueError, match="design"):
        pipeline.run_m2_backbone_and_drift({}, **args)


def test_actual_holdout_failure_stops_measurement() -> None:
    with pytest.raises(ValueError, match="HOLDOUT_RESIDUAL"):
        pipeline.run_m2_backbone_and_drift(snapshots(), dimension=8, epochs=1, run_positive_control=False)


def test_complete_comparisons_have_identifiable_folds(monkeypatch) -> None:
    values = []

    def complete(x, y, folds, k, **kwargs):
        d = np.linspace(.1, .8, len(x)) + len(values) * .001
        values.append(d)
        return d, [dict(fold=i, valid=True) for i in range(k)]

    monkeypatch.setattr(pipeline, "crossfit_distances", complete)
    m = pipeline.run_m2_backbone_and_drift(snapshots(), dimension=8, epochs=1, run_positive_control=False)
    g3 = m["transition_g3"][0]
    assert g3["all_folds_valid"]
    assert len(g3["valid_folds_by_comparison"]) == 9
    assert set(g3["valid_folds_by_comparison"].values()) == {5}
    assert m["drift_df"].available.all()
    np.testing.assert_array_equal(m["drift_df"]["delta_time"], np.nanmedian(values[:3], axis=0))
    expected = pipeline.entity_scores(np.nanmedian(values[:3], axis=0), np.nanmedian(values[3:9], axis=0),
                                      np.zeros(80, dtype=int), 50, 1e-4, mad_threshold=1e-12)
    np.testing.assert_array_equal(m["drift_df"].sed_plus, expected["sed_plus"])
