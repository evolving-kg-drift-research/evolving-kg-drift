"""Summarize the complete synthetic archive without any model selection."""

from __future__ import annotations

import csv
import json
import platform
import sys
from datetime import datetime, timezone


import numpy as np
from simulate import FILES, OUT, PLAN, digest, korn_graubard_wilson_ci


def main() -> None:
    reg = OUT / "registration.json"
    meta = json.loads(reg.read_bytes())
    if digest(reg) != sys.argv[1] or meta["hashes"] != {
        str(p): digest(p) for p in FILES
    }:
        raise ValueError("pin")
    paths = [OUT / f"trial{i:03}.npy" for i in range(256)]
    data = np.stack([np.load(p, allow_pickle=False) for p in paths])
    if data.shape != (256, 8, 48, 3, 3, 3) or not np.isfinite(data).all():
        raise ValueError("incomplete")
    if not (
        (data[:, :, :, 0] >= 0)
        & (data[:, :, :, 0] <= data[:, :, :, 1])
        & (data[:, :, :, 1] <= 1)
    ).all():
        raise ValueError("rates")
    tables: dict[str, list[dict]] = {"summary": [], "strata": [], "trials": []}
    for s, name in enumerate(PLAN["scenarios"]):
        x = data[s * 64 : (s + 1) * 64]
        n = np.tile(np.repeat(PLAN["sizes"], 4, axis=0), (64, 1))
        flags = []
        for m, method in enumerate(PLAN["methods"]):
            ci = korn_graubard_wilson_ci(x[:, :, :, 0, m].reshape(-1, 48, 3), n)
            flags.append(
                np.where(ci["inside"], 1, np.where(ci["outside"], -1, 0)).reshape(
                    64, 8, 3
                )
            )
        for m, method in enumerate(PLAN["methods"]):
            z = flags[m]
            fail = (z == -1).sum((1, 2))
            inside = (z == 1).sum((1, 2))
            diff = (fail > 0).astype(float) - (flags[1] == -1).any((1, 2))
            key = dict(scenario=name, method=method)
            tables["summary"].append(
                dict(
                    **key,
                    any_fail=int((fail > 0).sum()),
                    all_inside=int((inside == 24).sum()),
                    mean_inside=inside.mean(),
                    mean_uncertain=(24 - inside - fail).mean(),
                    mean_fail=fail.mean(),
                    risk_diff_EB=diff.mean(),
                    paired_mcse=diff.std(ddof=1) / 8,
                )
            )
            for r in range(64):
                tables["trials"].append(
                    dict(**key, replicate=r, inside=inside[r], fail=fail[r])
                )
            for g in range(8):
                for k in range(3):
                    rates = x[:, g, :, :, m, k].mean(1)
                    tables["strata"].append(
                        dict(
                            **key,
                            size=sum(PLAN["sizes"][g // 4]),
                            rho=PLAN["rho"][g // 2 % 2],
                            replica="AB"[g % 2],
                            bucket=k,
                            null=rates[:, 0].mean(),
                            shift=rates[:, 1].mean(),
                            q_log=rates[:, 2].mean(),
                            null_mcse=rates[:, 0].std(ddof=1) / 8,
                            inside=int((z[:, g, k] == 1).sum()),
                            fail=int((z[:, g, k] == -1).sum()),
                        )
                    )
    for name, rows in tables.items():
        with (OUT / (name + ".csv")).open("x", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    manifest = dict(
        experiment_id=OUT.name,
        protocol_version="v1-draft",
        seed=PLAN["seed"],
        git=dict(commit=meta["commit"], dirty_state=meta["dirty_state"]),
        inputs=dict(
            data_hash=digest(FILES[0]),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            config_hash=digest(reg),
            synthetic_only=True,
            hashes=meta["hashes"],
        ),
        environment=dict(
            python=meta["python"], numpy=meta["numpy"], os=platform.platform()
        ),
        hardware=dict(cpu=platform.processor(), ram=16890519552),
        artifacts=dict(hashes={p.name: digest(p) for p in sorted(OUT.iterdir())}),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="QRVAR",
        ),
    )
    with (OUT / "manifest.json").open("x", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)


if __name__ == "__main__":
    main()
