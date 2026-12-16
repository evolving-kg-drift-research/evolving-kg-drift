from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import b1_contract as c
import run_b1 as run
import verify_b1 as verify


def test_schedule() -> None:
    keys = list(c.keys())
    assert len(keys) == len(set(keys)) == 192
    assert len({c.domain(k, j) for k in keys for j in range(7)}) == 1344
    assert c.config()["trains"] == 8640


def test_lto() -> None:
    b = np.zeros(51, dtype=int)
    cal = np.linspace(0.01, 0.4, 306).reshape(6, 51)
    d = cal[2].copy()
    x = run.score(d, cal, b)
    cal[:, 0] = 1.0
    assert np.array_equal(x[0], run.score(d, cal, b)[0])
    d[0] = x[0, 3]
    assert run.score(d, cal, b)[0, 4] == 0
    d[0] = np.nextafter(d[0], np.inf)
    assert run.score(d, cal, b)[0, 4] == 1
    np.testing.assert_allclose(run.score(d, cal, b), verify.oracle(d, cal, b))
    for bad in (np.ones_like(cal), cal[:5], cal * np.nan):
        with pytest.raises(ValueError):
            run.score(d, bad, b)
    with pytest.raises(ValueError):
        run.score(d[:-1], cal[:, :-1], b[:-1])


def fixture_specs() -> dict:
    edges = [
        (f"h{(i + j) % 30}", "r", f"v{i}")
        for i in range(180)
        for j in range((1, 4, 6)[i % 3])
    ]
    ids = sorted({e for h, _, t in edges for e in (h, t)})
    degree = [sum(e in (h, t) for h, _, t in edges) for e in ids]
    return {
        "T01": (
            dict(
                entities=ids, degree=degree, relations={"r": 0}, triples=sorted(edges)
            ),
            60,
            {"r": 120},
        )
    }


def test_fixture_training_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    specs = fixture_specs()
    key = next(c.keys())
    monkeypatch.setattr(c.a, "EPOCHS", 1)
    data = run.block(specs, key, map)
    graph = specs["T01"][0]
    same = c.a.train_worker(("base", graph, 13, c.domain(key, 0)))[2]
    np.testing.assert_array_equal(data["0_base"][0], same)
    f = tmp_path / c.path_for(key)

    def store() -> None:
        np.savez(f, **data)
        f.with_suffix(".json").write_text(
            json.dumps(
                dict(
                    config_hash="test",
                    key=list(key),
                    elapsed=1,
                    sha256=c.sha256_file(f),
                )
            )
        )

    store()
    result = verify.inspect_block(tmp_path, specs, key, "test")
    assert run.metrics(*result) == verify.rates(*result)
    with pytest.raises(ValueError, match="Receipt"):
        verify.inspect_block(tmp_path, specs, key, "another")
    data["positive"][1, 1] += 0.1
    store()
    with pytest.raises(ValueError, match="Score replay"):
        verify.inspect_block(tmp_path, specs, key, "test")
    data["1_base"] = data["0_base"]
    store()
    with pytest.raises(ValueError, match="Repeated"):
        verify.inspect_block(tmp_path, specs, key, "test")


def test_intervals_and_stopping() -> None:
    values = [i / 100 for i in range(16)]
    for n in (None, 12, 60):
        np.testing.assert_allclose(run.interval(values, n), verify.interval(values, n))
    rows = {
        k: {"cal/0": (0.25 + k[-1] / 100, 60), "sens/2": (0.0, 4)} for k in c.keys()
    }
    for ci in [run.interval, verify.interval]:
        report = verify.summarize(rows, ci)
        assert report["screening"] == "CLEAR_FAIL" and not report["certified"]
        assert report["cells"]["T01/random/A/sens/2"][-1] == "INCONCLUSIVE"
    rows.pop(next(c.keys()))
    with pytest.raises(ValueError, match="Incomplete"):
        verify.summarize(rows)


def test_cli_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(c, "inputs", lambda: ({}, dict(config_hash="abc")))
    monkeypatch.setattr(run, "run", lambda *args: pytest.fail("Unexpected training"))
    with pytest.raises(SystemExit) as exc:
        run.main(["--help"])
    assert exc.value.code == 0
    for args in (
        ["execute"],
        ["execute", "--binding", "abc", "--run-id", "../x"],
        ["resume", "--binding", "bad", "--run-id", "b1_dev_test"],
    ):
        with pytest.raises(ValueError):
            run.main(args)


def test_stream_identity_and_folds() -> None:
    g = fixture_specs()["T01"][0]
    traces = c.coupling(dict.fromkeys(["6_base", "6_growth", "6_positive"], g), "test")
    for row in traces:
        assert row["same_negative_id"] == row["same_side"] == row["shared"]
        assert row["mean_absolute_rank_change"] == 0
    x = np.random.default_rng(1).normal(size=(3, 210, 64))
    folds = np.arange(210) % 5
    assert np.max(abs(run.distance(x, x, folds))) < 1e-12
    with pytest.raises((ValueError, RuntimeError)):
        run.distance(x, np.zeros_like(x), folds)


def test_close_resume_and_tamper(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = tmp_path / "b1_dev_fake"
    keys = list(c.keys())[:16]
    monkeypatch.setattr(c, "keys", lambda: iter(keys))
    binding = {"config_hash": "fixture"}
    monkeypatch.setattr(c, "inputs", lambda: ({}, binding))
    monkeypatch.setattr(c.a, "get_git_info", lambda *args: ("fixture", True))

    def dummy_block(specs: dict, key: c.Key, mapper: object) -> dict:
        if key[-1] == 2 and not (out / "go").exists():
            raise RuntimeError("interrupt")
        return {"block": np.array(key[-1])}

    monkeypatch.setattr(run, "block", dummy_block)

    def dummy_replay(directory: Path, specs: dict, key: c.Key, config: str) -> tuple:
        b = np.repeat(np.arange(3), 10)
        tiers = np.tile(["direct_target", "far_isolated"] * 5, 3)
        x = np.zeros((30, 5))
        x[: key[-1], 0] = 1
        x[: key[-1], 4] = 1
        x[:, 2] = np.arange(30)
        return b, tiers, x, x

    monkeypatch.setattr(verify, "inspect_block", dummy_replay)
    with pytest.raises(RuntimeError, match="interrupt"):
        run.run(out, {}, binding, 1, False)
    (out / "go").touch()
    run.run(out, {}, binding, 1, True)
    (out / "go").unlink()
    assert verify.verify(out)["blocks"] == 16
    with pytest.raises(ValueError, match="Sealed"):
        run.run(out, {}, binding, 1, True)
    with pytest.raises(FileExistsError):
        run.run(out, {}, binding, 1, False)
    (out / "summary.json").write_text("{}")
    with pytest.raises(ValueError, match="Artifact hashes"):
        verify.verify(out)
    manifest = json.loads((out / "manifest.json").read_bytes())
    manifest["artifacts"]["hashes"]["summary.json"] = c.sha256_file(
        out / "summary.json"
    )
    (out / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises((KeyError, ValueError)):
        verify.verify(out)


def test_intervention_cross_process_determinism() -> None:
    """M2-B1-001 regression: multi-relation 6_positive must be invariant to PYTHONHASHSEED."""
    script = """
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path("research_notes/M2-B5-20261213/measurement").resolve()))
import run_a1_screening as a
rels = ("r0", "r1", "r2")
edges = [
    (f"h{(i + j) % 30}", rels[(i + j) % 3], f"v{i}")
    for i in range(180)
    for j in range((1, 4, 6)[i % 3])
]
ids = sorted({e for h, _, t in edges for e in (h, t)})
deg = [sum(e in (h, t) for h, _, t in edges) for e in ids]
base_g = dict(
    entities=ids,
    degree=deg,
    relations={r: idx for idx, r in enumerate(rels)},
    triples=sorted(edges),
)
counts = {"r0": 60, "r1": 60, "r2": 60}
ext, _, _ = a.build_synthetic_extension_graph(
    base_g, 60, counts, skew=False, ext_domain="m2-b1-001-test", prefix="SYN"
)
pos, meta = a.build_50pct_intervention_graph(
    base_g, ext, counts, tid="T01/A", family="random", block=0
)
print(json.dumps({"triples": pos["triples"], "targets": meta["targets"], "tiers": meta["tier_by_entity"]}, sort_keys=True))
"""
    outs = []
    for hseed in ("0", "1"):
        env = {**os.environ, "PYTHONHASHSEED": hseed}
        res = subprocess.check_output(
            [sys.executable, "-B", "-c", script], env=env, text=True
        )
        outs.append(res.strip())
    assert outs[0] == outs[1]
