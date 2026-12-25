# SED⁺-QR · Dev 128

Owner-approved exploratory experiment under [AMEND-2026-014](../../amendments/AMEND-2026-014.yaml). See [the design](plan.json). Only the Dev manifest and T01, T02, T03 snapshot inventory of `m1_prod_dryrun_20261210` supply research data. T03 supplies growth counts. No post-transition topology enters a generator. No QA or locked run inputs.

## Execution record

From the repository root under Ubuntu WSL with Windows Git on PATH, CPython 3.11, and the existing project environment. The C implementation expects AVX2. A private installation of ziglang 0.13.0 is used for compilation only.

```bash
p=/home/ducan/.venv-evolving-kg/bin/python
q=research_notes/SED-QR-Dev-v1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
z=/home/ducan/.cache/sedqr-dev-compiler/ziglang/zig
$z cc -O3 -mavx2 -ffp-contract=off -shared -fPIC "$q/paired.c" -o "$HOME/.cache/paired-qr-v1.so"
$p -m pytest -q -p no:cacheprovider "$q/test_sedqr.py" "$q/test_summary.py"
$p "$q/sedqr.py" preflight
```

The authorized run used `sedqr.py run` with the reviewed preflight hash at commit `19d22e7`. The hash binds the 128 graph plans, input data, source and backend binary. The output directory `outputs/sedqr_dev128_20261225_v1` is exclusive. Resume only checks a matching unsealed run and validates previously completed blocks. Never overwrite an existing run. The separate `summarize.py` reads the sealed training manifest, verifies hashes, rebuilds plans, checks LTO against the B1 oracle and refits both regression models with a second implementation. It creates a distinct score archive and CSV report under `reports/sedqr_dev128_20261225_v1`.

## Reproduction details

- Parallelism is over independent blocks. Each model uses the same ID initialization and split RNG streams as B1. The native path starts from CPython RNG state and shares slot-wise proposal words within a domain. The gradient updates remain sequential and preserve arithmetic order. Exceeding native bounds aborts the block.
- Each NPZ stores the original-ID weights for 22 graphs, ordered by the verified base entity mapping. Array names use x followed by domain 0–6 and arm 0 base, 1 growth, 2 full rewiring, 3 same-relation swap at nominal 50% in domain 6 only. Seed order is 13, 37, 101.
- Graph intervention masks use 1 for targets, -1 for changed endpoints outside the target set and 0 for untouched. Rewiring holds the growth ID mapping fixed. An old entity may become isolated. Swap masks use the original B1 tiers.
- In the score files, column order is M0, M1, M2, M3 for both flags and scores. M0–M2 share the original continuous B1 score as a ranking diagnostic, with different decision rules. M3 reports excess divided by the distance between the two-null cutoff and the B1 median. The strict cutoff does not require the evaluation mask.
- Percentile bootstrap draws are paired across comparisons and stratified by transition, growth mechanism and replica. Cells with a zero denominator in a block condition on defined blocks. Counts in the CSV are totals, rates are means of block rates. The pooled result averages eight cells. Constant samples lack a primary interval. Separate supplemental Hoeffding bounds on independent bounded block rates are supplied only in those cases, conditional on the historical graphs and available blocks. They never enter the pilot criteria. All intervals are pointwise.
- Per-group tables refer to three arms. In growth the FPR fields record the negative flag rate on all old nodes. In rw and swap they record flags on untouched nodes only. Check coverage before interpreting a metric. No result changes G3 or promotes a score into production.
