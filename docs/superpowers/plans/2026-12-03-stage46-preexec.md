# Stage 4.6 Pre-execution Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for inline implementation; no Stage 4.6 production execution.

**Goal:** Prepare a validated executable Stage 4.6 package and an evidence-based enrichment assessment, then pause.
**Architecture:** Offline deterministic membership decisions and cluster projection, backed by immutable Stage 4.5 ancestry and external evidence reviews. Pending evidence prevents scientific acceptance.
**Tech Stack:** Existing Python 3.10/3.11, PyArrow, BeautifulSoup, YAML and pytest; no new dependency.
**Spec:** `docs/superpowers/specs/2026-12-03-stage46-preexec-design.md`.

## Global constraints

- Follow both user-selected scientific rules in the spec. No network, production execution, synthetic production defaults or downstream selection features.
- Preserve historical artifacts and the Stage 4.5 workspace. Do not touch locked test.
- Scope edits to producer/contracts/runner, tests, policy and preparation/audit files; preserve unrelated dirty files.

## Review focus

- Conflicting, malformed and naive publication dates must not become accepted timestamps.
- Shared body text must not promote an ineligible membership through an eligible sibling.
- A valid-looking review must be bound to exact body bytes and an actual ontology relation.
- Missing reviews and unaudited decisions must not become scientific PASS.
- New producer code must not reinterpret or overwrite the frozen Stage 4.5 run.

### Task 1: Decision engine and contracts

**Files:** new `src/kg_pipeline/stage_4_6.py`, `tests/kg_pipeline/test_stage46_activation.py`, `config/filter_policy_v2.yaml`; modify `src/kg_pipeline/contracts.py`, `config/schema.yaml`.
**Interfaces:** publication evidence from raw bytes; reviewed body evidence; `build_filter_decisions(...) -> (decision_rows, corpus_rows, audit)`; typed `filter_decisions` and `corpus_filtered`.
- [ ] Write and run failing tests for date policy, unsupported reviews, pending behavior and membership conservation.
- [ ] Implement minimal engine, evidence validation and typed contracts.
- [ ] Run engine/contract tests; expected PASS with no promotion of pending rows.

### Task 2: Producer, ancestry and read-only preflight

**Files:** `stage_4_6.py`, `acceptance_runner.py`, corresponding tests.
**Interfaces:** `run_stage_4_6(...)` consumes locked input refs and predecessor; `evaluate_stage_4_6_readiness(...)` never writes production outputs.
- [ ] RED: test missing/wrong predecessor, changed input, new child lineage, deterministic outputs and absence of writes during preflight.
- [ ] Implement immutable producer/manifest, dispatcher and scoped schema checks.
- [ ] Run activation/ancestry regressions; expected PASS. Unreviewed audit remains scientific BLOCKED.

### Task 3: Real preparation, assessment and pause

**Files:** preparation script under `scripts/`; `docs/audit/M1-S46-PREEXEC-01/`; `docs/PROGRESS.md`; append-only decision entry for the approved semantic policy.
- [ ] Prepare hash-bound real inputs and review template; never fabricate completed reviews.
- [ ] Profile current data offline; separate diagnostic counts from accepted corpus counts.
- [ ] Package executable preflight/command and all remaining scientific blockers; do not run Stage 4.6.
- [ ] Run appropriate regression suite and Ruff; independently review changes and report exact verification tiers.
- [ ] Pause with detailed project status and next decisions, including targeted enrichment needs and what cannot yet be measured.

## Execution ledger

- Stage 4.5: complete; producer/readiness/independent Parquet checks PASS, parent 5,000 files unchanged.
- User's publication-date and content-evidence choices: received explicitly in this session.
- Tasks 1–2 complete: engine/contracts/runner plus independent review corrections; RED failures observed, final affected regression 91 passed, Ruff PASS. Root checkout is feature branch `codex/x1-data-pilot`; old production workspace stays frozen and separate.
- Task 3 complete within preparation scope: real preflight `m1_s46_ready_02` technical PASS, scientific BLOCKED (0 content reviews); offline profile and 4,957-item review queue published. No Stage 4.6 production execution; pause requested by user is now in effect. No commit and no fresh-clone certification for this wave.
- Ruling: test initially expected the tables directory absent, but `init_run` creates an empty directory. Assert no output files instead; no weakening of production checks.
- Ruling: preserve failed preflight/profile and create ready_02/reviewed_profile after fixing rationale comparison and Wayback original-URL ownership. Window and evidence criteria unchanged; no outcome-driven selection.
- Ruling: compress raw transport in the verified bundle to avoid the Windows JSON string-size limit and repeated small-file I/O; verify original uncompressed raw/body hashes. No semantic data change.
