from __future__ import annotations
import csv
import json
import platform
from datetime import datetime, timezone
import numpy as np
from experiment import (
    OUT,
    D,
    FILES,
    SEED,
    ARMS,
    MODELS,
    JOBS,
    N,
    p as source,
    digest,
    group,
)

PIN = "a200d65998073f8d5a76dc25ca11e041bd18c1801e6afa58bd2752fa3647ca93"
DEST = OUT.with_name(OUT.name + "_analysis")


def main() -> None:
    if not __debug__:
        raise RuntimeError("checks required")
    reg = OUT / "registration.json"
    meta = json.loads(reg.read_bytes())
    assert digest(reg) == PIN and meta["config"]["hashes"] == {
        str(p): digest(p) for p in FILES
    }
    rec = OUT / "receipts.txt"
    lines = [line.split() for line in rec.read_text().splitlines()]
    assert [(k, int(r)) for k, r, h in lines] == JOBS
    hashes = {str(OUT / f"{k}{int(r):03}.npz"): h for k, r, h in lines}
    assert len(set(hashes.values())) == 560
    hashes.update({str(reg): PIN, str(rec): digest(rec)})
    assert hashes == {str(f): digest(f) for f in OUT.iterdir()}
    rows = []
    checks = 0
    for kind, r in JOBS:
        with np.load(OUT / f"{kind}{r:03}.npz", allow_pickle=False) as f:
            if r in (3, 39):
                g = r % 8
                for name, v in group(kind, r, g).items():
                    np.testing.assert_array_equal(f[name][g], v)
            if kind == "id":
                np.testing.assert_array_equal(
                    f["flags13"][:, -1], f["flags23"][:, -1, :, :13]
                )
                np.testing.assert_array_equal(f["scale13"], f["scale23"][:, :13])
            for size in [13, 23] if kind == "id" else [0]:
                counts = N.copy()
                if size:
                    counts[:, 2] = size
                suf = str(size) if size else ""
                hits = f["hits" + suf]
                if size:
                    flags = f["flags" + suf]
                    scale = f["scale" + suf]
                    np.testing.assert_array_equal(flags.sum(-1), hits[:, :, :, 2])
                for j, name in enumerate(MODELS if size else ARMS):
                    h = hits[:, j]
                    x = h / counts[:, None, :]
                    assert ((x >= 0) & (x <= 1)).all()
                    ci = source.old.korn_graubard_wilson_ci(x, counts)
                    p = x.mean(1)
                    v = x.var(1, ddof=1)
                    eff = 48 * np.minimum(
                        counts, np.maximum(p * (1 - p), 1e-12) / np.maximum(v, 1e-24)
                    )
                    lower = (p - 0.02) * np.sqrt(eff / 0.0196)
                    u = (p - 0.09) * np.sqrt(eff / 0.0819)
                    t = 2.01174051
                    ok = (v > 1e-24) & (lower >= t) & (u <= -t)
                    fail = (v > 1e-24) & ((lower < -t) | (u > t))
                    assert np.array_equal(ok, ci["inside"]) and np.array_equal(
                        fail, ci["outside"]
                    )
                    checks += 24
                    a = h[:, :, 2].sum(1)
                    row = dict(
                        kind=kind,
                        size=size,
                        arm=name,
                        r=r,
                        inside=ok.sum(),
                        all_ok=ok.all() * 1,
                        any_fail=fail.any() * 1,
                        invalid=(~ci["valid"]).sum(),
                        hub=p[:, 2].mean(),
                        hub_fail=fail[:, 2].sum(),
                        clip=f["clip"].sum() if size else f["clip"][:, j].sum(),
                    )
                    if not size:
                        under = fail[:, 2] & (p[:, 2] < 0.02)
                        target = under[0] and under[5]
                        gap = abs(a[4] - a[5]) >= 84
                        top = h[4, np.argsort(-h[4, :, 0], kind="stable")[:5], 2].sum()
                        concentration = a[4] > 0 and top * 90 >= 64 * a[4]
                        sparse = (
                            np.count_nonzero(h[4, :, 2]) >= 15
                            and np.count_nonzero(h[5, :, 2]) <= 5
                        )
                        triple = a[0] <= 2 and a[4] >= 90 and a[5] <= 6
                        row.update(
                            two=int(under.sum() >= 2),
                            target=int(target),
                            exact=int(target and fail.sum() == 2),
                            gap=int(gap),
                            joint=int(gap and target),
                            triple=int(triple),
                            focus=int(concentration),
                            active=int(a[4] > 0),
                            sparse=int(sparse),
                            combined=int(
                                triple and sparse and concentration and target
                            ),
                            high_focus=int(a[4] >= 90 and concentration),
                            T01A=a[0],
                            T02A=a[4],
                            T02B=a[5],
                        )
                    else:
                        y = flags[:, j]
                        m = y.sum(1)
                        share = m.max(1)[a > 0] / a[a > 0]
                        row.update(
                            low=y.transpose(0, 2, 1)[scale < 1].mean(),
                            high=y.transpose(0, 2, 1)[scale > 1].mean(),
                            active=(a > 0).sum(),
                            share=share.mean(),
                            flagged=(m > 0).mean(),
                            mse=(
                                (y[:, :24].mean(1) - 0.05) * (y[:, 24:].mean(1) - 0.05)
                            ).mean()
                            * 10000,
                            log_error=f["error" + suf][:, j].mean(),
                        )
                    rows.append(row)
    print("checked", checks)
    DEST.mkdir(exist_ok=False)
    for size in (0, 13, 23):
        data = [r for r in rows if r["size"] == size]
        with (DEST / f"trials{size}.csv").open(
            "x", encoding="utf8", newline=""
        ) as file:
            writer = csv.DictWriter(file, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
        keys = list(data[0])[4:]
        print(size, *keys)
        for name in MODELS if size else ARMS:
            z = np.array(
                [[r[k] for k in keys] for r in data if r["arm"] == name], float
            )
            assert np.isfinite(z).all()
            print(
                name,
                " ".join(
                    f"{(v.mean() if k in ['inside', 'hub', 'low', 'high', 'share', 'flagged', 'mse', 'log_error'] else v.sum()):.5g}"
                    for k, v in zip(keys, z.T)
                ),
            )
    m = dict(
        experiment_id=OUT.name,
        protocol_version="v1-draft",
        seed=SEED,
        git=dict(commit=meta["commit"], dirty_state=meta["dirty_state"]),
        inputs=dict(
            config_hash=PIN,
            data_hash=digest(rec),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            hashes=meta["config"]["hashes"]
            | {str(D / "results.py"): digest(D / "results.py")},
        ),
        hardware=dict(cpu=platform.processor(), ram=16890519552),
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
        ),
        artifacts=dict(hashes=hashes | {str(f): digest(f) for f in DEST.iterdir()}),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="P3b",
        ),
    )
    (DEST / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
