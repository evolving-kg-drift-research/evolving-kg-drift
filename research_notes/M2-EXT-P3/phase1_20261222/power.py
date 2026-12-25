"""Planning approximations only. Alpha .05 two-sided, target .80."""

from __future__ import annotations

import csv

import numpy as np
from core import LABELS
from locks import DATA, OUT, SEED, put, read
from scipy.optimize import brentq
from scipy.stats import binom, binomtest, norm

MC = 100000
CRIT = norm.ppf(0.975)


def hm(p: int, n: int, a: float = 0.9) -> float:
    q1 = a / (2 - a)
    q2 = 2 * a * a / (1 + a)
    return float(
        np.sqrt(
            (a * (1 - a) + (p - 1) * (q1 - a * a) + (n - 1) * (q2 - a * a)) / (p * n)
        )
    )


def power(d: float, se: float) -> float:
    return float(norm.sf(CRIT - d / se) + norm.cdf(-CRIT - d / se))


def mde(se: float) -> float:
    return brentq(lambda d: power(d, se) - 0.8, 0, 10 * se)


def sensitivity(n: int, p0: float) -> dict:
    x = np.arange(n + 1)
    reject = np.array(
        [binomtest(k, n, p0, alternative="two-sided").pvalue <= 0.05 for k in x]
    )

    def prob(p: float) -> float:
        return float(binom.pmf(x, n, p)[reject].sum())

    def limit(bound: int) -> float | None:
        if prob(bound) < 0.8:
            return None
        return abs(brentq(lambda p: prob(p) - 0.8, *sorted((p0, bound))) - p0)

    return dict(
        p0=p0,
        critical=x[reject].tolist(),
        size=prob(p0),
        mde_up=limit(1),
        mde_down=limit(0),
        power_up_05=prob(p0 + 0.05) if p0 <= 0.95 else None,
        power_down_05=prob(p0 - 0.05) if p0 >= 0.05 else None,
    )


def mc_sens(rng: np.random.Generator, counts: list, de: float) -> dict:
    # Intrablock beta-binomial model. Calibrate the discrete critical region under H0.
    n = sum(counts)
    leverage = sum(k * (k - 1) for k in counts) / n
    rho = min(max(de - 1, 0) / leverage, 1) if leverage else 0.0

    def draw(p: float) -> np.ndarray:
        total = np.zeros(MC, int)
        for k in counts:
            if k:
                if rho >= 1:
                    total += k * (rng.random(MC) < p)
                elif rho > 0:
                    concentration = 1 / rho - 1
                    total += rng.binomial(
                        k, rng.beta(p * concentration, (1 - p) * concentration, MC)
                    )
                else:
                    total += rng.binomial(k, p, MC)
        return abs(total - n * 0.5)

    threshold = np.quantile(draw(0.5), 0.95, method="higher")
    return dict(
        rho=rho,
        deff_used=1 + rho * leverage,
        critical_gt=threshold,
        size=(draw(0.5) > threshold).mean(),
        power_05=(draw(0.55) > threshold).mean(),
    )


def run() -> None:
    rng = np.random.default_rng(SEED)
    rows = []
    details = {}
    for ds in DATA:
        h = read(OUT / f"{ds}_relations.json")["channels"]
        s = read(OUT / f"{ds}_scores.json")["families"]
        for fam, v in s.items():
            for b in ("all", *LABELS):
                base = v["D"]["cells"][b]["margin_add"]
                full = v["DNR"]["cells"][b]["margin_add"]
                p, n = base["positives"], base["negatives"]
                counts = [int(q[3]) for q in base["block_counts"]]
                de = h[fam]["deff"][b]
                se = hm(p, n)
                independent = se * np.sqrt(2)
                paired = se * np.sqrt(0.4)
                # Proxy DEFF from negative mean variation across sixteen intact blocks.
                mc_se = paired * np.sqrt(max(1.0, de["eval_mean"]))
                noise = rng.standard_normal(MC) * mc_se
                samp = np.sort(noise)

                def empirical(
                    d: float, mc_se: float = mc_se, samp: np.ndarray = samp
                ) -> float:
                    bound = CRIT * mc_se
                    return (
                        np.searchsorted(samp, -bound - d)
                        + MC
                        - np.searchsorted(samp, bound - d)
                    ) / MC

                lo, hi = 0.0, 10 * mc_se
                for _ in range(36):
                    mid = (lo + hi) / 2
                    if empirical(mid) < 0.8:
                        lo = mid
                    else:
                        hi = mid
                exact = sensitivity(p, 0.5)
                delta = full["auroc"]["diff_D"]
                rows.append(
                    dict(
                        dataset=ds,
                        family=fam,
                        bucket=b,
                        n_pos=p,
                        n_neg=n,
                        positive_clusters=full["positive_clusters"],
                        small_pos=p < 20,
                        delta=delta,
                        se_hm=se,
                        mde_single=mde(se),
                        mde_independent=mde(independent),
                        mde_paired=mde(paired),
                        power_ind_05=power(0.05, independent),
                        power_paired_05=power(0.05, paired),
                        deff_mean=de["eval_mean"],
                        deff_flag=de["eval_flag"],
                        mde_mc=hi,
                        power_mc_05=empirical(0.05),
                        power_mc_observed=empirical(abs(delta)),
                        sens_mde_up=exact["mde_up"],
                        sens_power_05=exact["power_up_05"],
                    )
                )
                details["/".join((ds, fam, b))] = dict(
                    positive_counts=counts,
                    exact=exact,
                    exact_at_D=sensitivity(p, base["sensitivity"]["value"]),
                    mc_sensitivity=mc_sens(rng, counts, de["eval_flag"]),
                    mc_auc_size=empirical(0),
                    mde_paired_one_block_neg=mde(hm(p, n // 4) * np.sqrt(0.4)),
                )
    put("power.json", dict(simulations=MC, seed=SEED, cells=details, table=rows))
    with (OUT / "power.csv").open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    run()
