# Stage 4.6 preparation design

## Authority and stop point

The user authorized preparation to runnable state plus assessment of data enrichment, followed by a pause BEFORE Stage 4.6 production execution. Stage 4.5 is independently VERIFIED in `docs/audit/M1-S45-EXEC-01/`.

The user explicitly selected: (1) filter the historical window by source-supported publication date, never capture/acquisition substitution; missing/conflicting dates remain pending; (2) keywords assist discovery, while final domain/relation decisions require content evidence; uncertain cases remain pending, never automatic keyword rejection.

## Approach

Use an offline deterministic producer consuming verified Stage 4.5 ancestry, a versioned policy, corpus scope, ontology and content-review records. Reuse existing ArtifactRef, immutable Parquet storage and keyword matching. Do not reuse the legacy Dev filter, which additionally rejects short bodies and missing observation timestamps. Do not introduce hosted model decisions or network collection.

Review granularity: publication/source eligibility is per membership/raw blob; content review is per body variant. Keep one decision ledger row for each strict membership, carrying the actual cluster ID. An accepted cluster contains only explicitly accepted membership IDs. This prevents one eligible article version from silently admitting an ineligible version with identical body text.

Publication proof: inspect Article JSON-LD datePublished and article:published_time in the hash-verified raw HTML; reject naive/invalid timestamps and mark conflicting declarations pending. Evaluate dates in Vietnam UTC+07:00 within 2025-03-01 through 2026-08-31 inclusive. Do not fall back to dateModified, URL date, capture or retrieval time. Preserve candidates and raw-blob locator in the decision basis.

Content-review input: body variant and body hash, reviewer identity and attestation of full-body review, domain/relation booleans, ontology relation IDs when relation_possible=true, and one or more exact body spans with hashes. Missing reviews remain pending. Keyword hits are diagnostic only. A review is a separately supplied evidence record; the preparation script must not invent reviews or human identities.

## Output and acceptance

- `filter_decisions`: complete membership ledger. RESOLVED rows have INCLUDE/EXCLUDE; PENDING_REVIEW rows have null decision and explicit reason. Null is not an exclude decision.
- `corpus_filtered`: accepted clusters with eligible membership IDs, body variant, policy version and basis binding.
- JSON audit and human-readable audit report: conservation, include/exclude/pending counts; deterministic hash-ranked audit candidates from accepted and rejected sets; no automatic scientific audit certification.
- A completed producer execution is distinct from stage acceptance. Unresolved rows or unreviewed acceptance audit leave scientific Stage 4.6 BLOCKED. No Stage 4.7 advancement.

Missing semantic reviews can make the executable package technically runnable while its scientific readiness remains BLOCKED. Report this distinction explicitly; do not label the real corpus ready or complete by running fixtures.

## Preparation and enrichment assessment

Use the fixed real input scope (5,147 memberships, 4,957 body variants). Build a new preparation directory and run/workspace; preserve the Stage 4.5 workspace/code/config byte-for-byte. Pin parent acceptance, producer code, policy/ontology/review and source hashes. Preflight must be read-only and must not call the producer.

Profile sources, unique URLs/body variants, publication-date coverage/conflicts and months, existing archive coverage, body HOLD/short-body flags and diagnostic keyword hits. Do not infer relation counts, multi-hop paths, QA power or independent origins from article/keyword counts. Identify missing labels/evidence before proposing extra acquisition. All profiling is offline and does not alter corpus membership.

## Changes and verification

Builder review resolutions: publication candidates must belong to the current article URL (matching Article url/mainEntityOfPage, or unambiguous primary Article plus matching page canonical); unrelated article dates are ignored and ambiguous ownership stays pending. Equivalent UTC instants agree; any invalid owned declaration prevents acceptance. Duplicate/conflicting content reviews are rejected. HOLD and TITLE_SAPO_ONLY cannot be certified by a full-body-review boolean.

Decision precedence: validate all supplied evidence first (corruption is fatal); missing/conflicting publication evidence remains pending even if a content review would reject; verified out-of-window dates or disallowed source can exclude without a content review; otherwise unresolved body quality/content remains pending. Include requires all four conditions supported.

Acceptance audit: select up to 20 memberships per INCLUDE/EXCLUDE stratum by SHA-256 of fixed audit version and membership ID. Reviewer must attest all selected IDs and exact decision-table semantic hash; any disagreement or missing attestation blocks acceptance. An empty accepted corpus cannot certify a research corpus. These sample sizes are an operational review budget, not a scientific power or error-rate certification.

Implement `src/kg_pipeline/stage_4_6.py`; add typed public/runtime contracts and dispatcher support with ancestry-bound Stage 4.5 predecessor and stage-scoped schema checking. Add a preparation/profiling script, fixtures and integration tests. New policy is a new version; historical v1 remains unchanged. Tests cover date boundaries/conflicts, missing reviews, spoofed hashes/spans, per-membership eligibility, preservation/determinism, predecessor binding and no producer call during preflight. Run relevant regressions and repository lint. Preserve unrelated working-tree changes.
