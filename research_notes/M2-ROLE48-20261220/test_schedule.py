from __future__ import annotations
import statistics  # noqa: F401  # load before A1 adds src/statistics to path
import run as r
import pytest


def test_schedule() -> None:
    keys = r.keys()
    assert len(set(keys)) == 384
    assert {k[0] for k in keys} == {"T01", "T02"}
    assert len({d for key in keys for d in r.domains(key)}) == 2688
    assert all(
        not set(r.domains(k)).intersection({r.c.domain(k, i) for i in range(7)})
        for k in keys
    )
    assert 42 * len(keys) == r.CFG["trains"] == 16128


def test_inputs_and_order() -> None:
    specs, b = r.bind()
    assert set(b["snapshot_files"]) == {"T01", "T02", "T03"}
    for k in (r.keys()[0], r.keys()[-1]):
        plans, meta = r.jobs(specs, k)
        assert r.jobs(specs, k)[1] == meta
        assert len(plans) == 42
        assert all(sum(row[3] == d for row in plans) == 6 for d in meta["domains"])
        assert all("positive" not in row[0] for row in plans)


def test_reject_corrupted_receipt(tmp_path: r.Path) -> None:
    key = r.keys()[0]
    (tmp_path / (r.name(key) + ".npz")).write_bytes(b"bad")
    r.save(tmp_path / (r.name(key) + ".json"), dict(config_hash="x", sha256="bad"))
    with pytest.raises(ValueError):
        r.verify(tmp_path, key, {"config_hash": "x"})
