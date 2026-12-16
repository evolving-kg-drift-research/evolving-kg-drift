"""Recompute the four tables in memory and check their provenance."""
from __future__ import annotations

import csv
import io
import json

import simulate as s


def verify() -> None:
    out = s.ROOT/"outputs/m2_b51a_20261213"
    m = json.loads((out/"manifest.json").read_bytes())
    assert m["inputs"]["config_hash"] == s.sha256_json(s.P)
    assert m["inputs"]["data_hash"] == s.sha256_json([s.sha256_file(s.B4), s.sha256_file(s.STRUCT)])
    assert all(s.sha256_file(s.ROOT/name) == digest for name, digest in m["code"].items())
    for name, fn in (("cost", s.budget), ("icc", s.iccs), ("eb", s.eb), ("precision", s.precision)):
        path = out/(name+".csv")
        assert s.sha256_file(path) == m["artifacts"]["hashes"][path.name]
        rows = fn()
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        assert stream.getvalue().encode() == path.read_bytes(), name
        if name == "cost":
            for row in rows:
                n = row["screen"]+row["decision"]
                batches = n if row["mode"] == "fresh" else 2
                assert row["trains"] == 36*(2*batches*row["B"]+n*(2+row["interventions"]))
        print(name, len(rows), "identical", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    verify()
