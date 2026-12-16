# G2 Single-Rater Audit Report (`g2_std_v1_owner_v1` · 2026-12-16)

- **Status:** `SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION` (`scientific_certified = false`)
- **Verification Tier:** `EXECUTED` (unit tests `TESTED`, production artifact scoring `EXECUTED`, formal G2 `VERIFIED` pending dual adjudication & locked threshold annex)
- **Semantic SHA-256:** `ad57c995f800a5701a9330e0f6a7045c438405846e21621a64f2e5f7964f7fec`
- **Archived Zip SHA-256:** `8bbfec628ea05b4d5952c455962f1dbed8d3c893f538ef15f44c2d702bf80d72`
- **Pack Manifest SHA-256:** `f4d43dab6c1ef9339a518f6f19299e5ac852955cac2f8924e177f3449e341403`
- **Sampling Lock SHA-256:** `0b5edcee69033da8d3eedaa27a10ef2892891182f40dee96c33060efb01fe212`

## 1. Integrity & Provenance Checks (Fail-Closed)

- Blank template `outputs/g2_annotation/g2_std_v1_owner_v1/` integrity: **PASS** (0 modified files, `INV-03` preserved).
- All 6 CSV files timestamped strictly after `sampling_lock.json` (`2026-12-15T08:48:32Z`), 100% ID parity across all 99 Pool A/B articles and 122 Pool C–F items.
- Pool A+B gold validation: **99/99** articles complete (**94** with triples + **5** `khong_co_quan_he=Y`), **426** gold triples, **0** ontology/domain-range/ISO-date/duplicate errors.
- Verbatim `evidence_quote` check: **416/426** exact substring + **10** whitespace-normalized (**0** misses).

## 2. Pool A (80 Articles, Primary Unbiased Frame) & Pool B-only (19 Articles, Targeted Diagnostic)

> Per `sampling_lock.json`, Pool A (80 articles, including 2 S1∩S3 overlaps with Pool A weights) is the sole unbiased frame for primary Precision/Recall/F1. Pool B-only (19 articles) is strictly excluded from primary Recall and reported separately.

| Scope / Comparator | Articles | Gold | Pred | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Pool A · T10 Canonical KG (Unweighted)** | 80 | 249 | 143 | 82 | 61 | 167 | 57.34% | 32.93% | 41.84% |
| **Pool A · T10 Canonical KG (HT-Weighted, N=2603)** | 80 | 8461.4 | 5340.6 | 3023.2 | — | — | 56.61% | 35.73% | 43.81% |
| Pool A · S412 All Core-8rel (Comparator) | 80 | 249 | 168 | 103 | 65 | 146 | 61.31% | 41.37% | 49.40% |
| Pool B-only · T10 Canonical KG (Targeted Diagnostic) | 19 | 177 | 97 | 76 | 21 | 101 | 78.35% | 42.94% | 55.47% |

- **Pool A HT-Weighted 95% Bootstrap CIs (10,000 draws, seed 20261216):** Precision `[45.00%, 68.51%]`, Recall `[27.63%, 43.96%]`, F1 `[34.95%, 52.46%]`.
- **Single-unit strata note:** 4 `zero_claim` strata have `stratum_n = 1` (`genk_ai_tech|W2_2025-09_to_2026-02|zero_claim, tuoitre_congnghe|W1_2025-03_to_2025-08|zero_claim, vietnamnet_congnghe|W1_2025-03_to_2025-08|zero_claim, vnexpress_sohoa|W1_2025-03_to_2025-08|zero_claim`); collapsed-zero-claim Taylor FPC 95% CIs: Precision `[43.60%, 69.61%]`, Recall `[26.60%, 44.86%]`.
- **Zero-claim stratum (`s2_zero_claim`, 20 articles):** 18/20 articles contained gold triples (45 missed gold triples).

### Pool A Per-Relation Breakdown (T10 Canonical KG)

| Relation | Gold | Pred | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `acquired_by` | 0 | 0 | 0 | 0 | 0 | — | — | — |
| `based_on` | 5 | 2 | 1 | 1 | 4 | 50.00% | 20.00% | 28.57% |
| `developed_by` | 47 | 66 | 27 | 39 | 20 | 40.91% | 57.45% | 47.79% |
| `integrated_into` | 22 | 3 | 0 | 3 | 22 | 0.00% | 0.00% | — |
| `invested_in` | 0 | 0 | 0 | 0 | 0 | — | — | — |
| `partners_with` | 27 | 14 | 9 | 5 | 18 | 64.29% | 33.33% | 43.90% |
| `released_by` | 23 | 20 | 12 | 8 | 11 | 60.00% | 52.17% | 55.81% |
| `works_at` | 125 | 38 | 33 | 5 | 92 | 86.84% | 26.40% | 40.49% |

## 3. Pools C, D, E, F Adjudication Metrics (Single-Rater `owner_v1`)

| Pool | Metric | k / n | Rate | Wilson 95% CI | Dual-Adjudication Units |
|---|---|---:|---:|---:|---:|
| **C** (`released_by` G07) | `supported` | 27/30 | 90.00% | [74.38%, 96.54%] | 6/30 |
| **C** (`released_by` G07) | `entity_link_correct` | 30/30 | 100.00% | [88.65%, 100.00%] | 6/30 |
| **C** (`released_by` G07) | `temporal_correct` (3 NA) | 27/27 | 100.00% | [87.54%, 100.00%] | 6/30 |
| **C** (`released_by` G07) | `span_semantically_supports` | 23/30 | 76.67% | [59.07%, 88.21%] | 6/30 |
| **D** (Out-of-frame siblings) | `supported` | 33/40 | 82.50% | [68.05%, 91.25%] | 8/40 |
| **D** (Out-of-frame siblings) | `entity_link_correct` | 40/40 | 100.00% | [91.24%, 100.00%] | 8/40 |
| **D** (Out-of-frame siblings) | `temporal_correct` (4 NA) | 33/36 | 91.67% | [78.17%, 97.13%] | 8/40 |
| **D** (Out-of-frame siblings) | `span_semantically_supports` | 33/40 | 82.50% | [68.05%, 91.25%] | 8/40 |
| **C+D Combined** | `temporal_correct` (`n>=45` met) | 60/63 | 95.24% | [86.91%, 98.37%] | 14/70 |
| **E** (Non-accepted decisions) | `rejection_correct` | 21/32 | 65.62% | [48.31%, 79.59%] | 8/32 |
| **F** (Multi-source / copy) | `copy_classification_correct` (`n>=15` met) | 19/20 | 95.00% | [76.39%, 99.11%] | 4/20 |

## 4. Key Error Taxonomy Findings & Remaining Blockers

- **Triple Audit Breakdown (Pool A+B, T10 Canonical KG):** `{"FN_3B1_FILTERED_IN_S412": 25, "FN_NEAR_MISS_1_ENDPOINT": 20, "FN_OTHER": 223, "FP_CROSS_RELATION_SAME_PAIR": 19, "FP_NEAR_MISS_1_ENDPOINT": 18, "FP_OTHER": 45, "TP": 158}`.
- **3B-1 Filter Drop:** In Pool A, comparing S412 accepted `core_8rel` (103 TP) vs T10 Canonical KG (82 TP) shows **21** valid gold triples were accepted in Stage 4.12 but filtered by 3B-1 projection rules.
- **Pool E False Rejections:** **11/32** non-accepted claims were falsely rejected (`by_decision_type = {"NON_ASSERTED_HEDGED": {"ok": 5, "wrong": 3}, "NON_ASSERTED_NEGATED": {"wrong": 7, "ok": 1}, "PENDING_REVIEW": {"ok": 8}, "QUARANTINED": {"ok": 7, "wrong": 1}}`).
- **Remaining Blockers for Formal G2 Certification:**
  1. `PENDING_SECOND_ANNOTATOR_AND_DUAL_ADJUDICATION_54_UNITS` (28 Pool A/B + 6 C + 8 D + 8 E + 4 F).
  2. `NO_LOCKED_G2_NUMERIC_THRESHOLD_ANNEX` (per `docs/audit/m1_acceptance_design_v3/quality.md` and `decisions/decision_log.jsonl`).

