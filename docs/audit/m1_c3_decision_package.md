# C3 schema and temporal decision package

**Status: REVIEW REQUIRED — this is a proposal, not an approved scientific decision.**

Date: 2026-09-28

Branch: `reconcile/pipeline-drift-compliance`
Baseline: `922e319bfca1066ad42577cbd5f4ff8c9c87433e`

This package records the decisions required to complete C3. It does not change
`decisions/decision_log.jsonl`, schema/configuration, timestamps, or production
artifacts. The master specification remains authoritative. No C3 semantic
choice is treated as approved until the responsible scientific authority accepts
it and the approved decision is appended to the decision log.

## Evidence from the current checkout

The read-only `audit-schema` command returned **BLOCKED** for 9 of 17 declared
tables. The schema file is version `1.0.0`, with physical SHA-256
`48ad42f86088ae0e9ca8b8cbb158017bf8ec14e0d450fdeff523bf59e6902840`.

The nine mismatches are `source_registry`, `raw_source_versions`,
`document_clusters`, `corpus_filtered`, `entity_mentions`,
`entity_mapping_versions`, `claims`, `adjudication_decisions`, and
`fact_versions`. Several contracts have no same-named runtime table. Existing
runtime names such as `extracted_claims` and `entity_mappings` are not assumed
to be lossless replacements for `claims` and `entity_mapping_versions`.

For `fact_versions`, the YAML requires `FactVersionID`, `LogicalFactID`,
`accepted_into_kg_at`, `adjudicated_at_real`, `adjudication_rule_version`,
`object_value`, `ontology_version`, `raw_source_id`, `retrieved_at_real`,
`scope`, and `url`, which are absent from the PyArrow schema and dataclass.
The runtime instead includes fields such as `fact_version_id`,
`logical_fact_id`, `ingested_at_real`, span fields, `evidence_text_hash`, and
`source_url`. The current checker compares field names; `schema.yaml` does not
yet declare physical types or nullability.

The master specification requires both
`evidence_observed_at <= known_at` and
`accepted_into_kg_at <= known_at`, followed by validity, revision, tombstone,
and mapping-as-of handling. It separates those scientific known-time fields
from project provenance (`retrieved_at_real`, ingestion, adjudication). The
current runtime has no `accepted_into_kg_at` field and the adjudication runner
deliberately blocks without a verified Stage 4.10 temporal input artifact.

## Decisions requiring approval

1. **Public schema and version.** Confirm that `config/schema.yaml` remains the
   public contract authority and specify the next contract version. Decide
   whether its declared field names remain the canonical Parquet names, with
   explicit serializer mappings where Python names differ, or whether a
   versioned rename is required. Define Arrow physical types and nullability
   for every field. No implicit aliases or dropped fields are permitted.

2. **FactVersion clock placement.** Preserve the distinct meanings of
   `valid_from`/`valid_to`, `evidence_observed_at`, `accepted_into_kg_at`,
   `retrieved_at_real`, `ingested_at_real`, and `adjudicated_at_real`. Confirm
   which record stores each clock and its evidence reference. In particular,
   decide whether `ingested_at_real` is part of the versioned FactVersion
   contract or remains in a separately linked project-provenance artifact.
   It must never substitute for either known-time field.

3. **Evidence-observation basis.** Specify which Stage 4.10 evidence types can
   establish when information was publicly observable, how basis and confidence
   are represented, and what review/eligibility result applies when evidence
   cannot establish that time. The master specification forbids substituting
   retrieval time, declared publication time, or event validity without an
   approved basis rule.

4. **KG-acceptance clock.** Specify the event that supplies
   `accepted_into_kg_at`, how it is independently recorded, and how it relates
   to (but remains distinguishable from) `adjudicated_at_real`. Missing
   acceptance evidence must block publication or follow an expressly approved
   review policy; no default timestamp is proposed.

5. **Migration and reprocessing.** Approve the affected stage range and
   invalidation plan for a new schema version. The candidate impact set is
   claims/temporal claims, adjudication decisions, FactVersions, quality
   certification, main-corpus freeze, KG events, boundaries, snapshots, and
   M2 manifests as applicable. Existing artifacts remain immutable; any
   rebuild uses a new run and records supersession/invalidation.

## Recommended implementation boundary

Once the above decisions are approved, implement the approved contract as a
typed machine-readable schema, validate exact names/types/nullability against
PyArrow and serializers, and add lossless round-trip tests. Keep the current
fail-closed temporal input guard until Stage 4.10 supplies an artifact with the
approved basis, confidence, source/proof reference, and independent project
clock evidence. Then run the schema audit and relevant contract tests before
considering C3 complete.

Until approval and the required Stage 4.10 artifact exist, C3 remains
**BLOCKED**, production adjudication/snapshot work remains blocked, and no
scientific decision-log entry should be added for this proposal.

## Table-scoped approvals recorded (2026-11-27)

The following two table-level contract decisions were approved by the PI on
2026-11-27 for `source_registry` and `raw_source_versions` (overall C3,
`config/schema.yaml`, Gate A, and Stage 4.4 production remain **BLOCKED**):

1. **Mandatory `raw_source_versions.source_id -> source_registry.source_id` foreign key.**
   Every `raw_source_versions` row must identify a registered source (`source_id`
   non-null, matching `source_registry.source_id` PK). Historical `retrievals` rows
   missing `source_id` or missing strict acquisition provenance stay in `retrievals`
   and remain blocked from entering `raw_source_versions`.
2. **`source_registry.rss` type (`string | null`).**
   For the current registry contract, `rss` uses Arrow `string` (`nullable: true`):
   a single URL string when a feed is declared in `config/sources.yaml`, or `null`
   when undeclared (rejecting list values on write). Supporting multiple feeds per
   source in the future requires an explicit schema version bump.
3. **`body_variants` stores `EXTRACTED` rows with `text_char_count > 0` only (all 11 business fields non-null).**
   Non-extracted or empty parser outcomes (`NOT_APPLICABLE_NON_TEXT`,
   `PARSER_NO_BODY_NODE`, `EMPTY_BODY`, `PARSER_ERROR`) never enter `body_variants`
   and remain recorded in `missing_coverage_ledger` and `document_memberships`.
4. **`body_variants.normalization_version = "clean-text-identity-v1"` recorded at creation; historical rows fail closed on span certification.**
   Newly created `body_variants` rows record `normalization_version` alongside
   blob SHA-256, `text_char_count`, and code-point span offsets bound to the stored
   blob text. Historical `body_variants` artifacts lacking explicit
   `normalization_version` evidence (such as the 4,745 rows in `v3_1`) remain
   readable for inventory inspection, receive no retroactive backfill, and are
   rejected fail-closed when certifying evidence spans.
5. **`raw_source_versions.raw_source_id` identity rule (`raw_source_state_v1`).**
   Each raw source content state is deterministically identified from
   `(source_id, raw_blob_sha256, final_url)` using versioned rule
   `raw_source_state_v1`, with `raw_source_versions.url = final_url` verbatim
   (full replay URL for Wayback). Distinct `final_url` locators on a shared CAS
   blob stay distinct states; distinct `requested_url` retrievals sharing the
   same `(source_id, raw_blob_sha256, final_url)` triple resolve to one
   `raw_source_id` and remain traceable to every `retrieval_id`.
6. **`raw_source_versions.retrieved_at_real` aggregation rule (`min` UTC).**
   When multiple strict retrievals prove the same `(source_id, raw_blob_sha256, final_url)`
   state, `raw_source_versions.retrieved_at_real` records `min(retrieved_at_real)`
   compared as timezone-aware UTC instants (acquisition axis only; snapshot
   eligibility remains governed by `evidence_observed_at`).
7. **`raw_source_versions.archive_or_revision_datetime` evidence consistency rule (fail closed on conflict).**
   Within each `raw_source_id` group, non-empty `archive_datetime` values are
   normalized to UTC: 0 distinct instants records `null`, 1 distinct UTC instant
   records that instant, and >=2 distinct UTC instants preserves all retrievals,
   withholds any certified `raw_source_versions` row for the disputed state, and
   records a `CONFLICTING_ARCHIVE_DATETIME` blocker in `missing_coverage_ledger`
   citing `raw_source_id` and every proving `retrieval_id`.
8. **`source_revision_edges` observed hash change rule (`observed_hash_change_v1`).**
   Scope: strict retrievals of the same run. Locator = `(source_id, final_url)`
   verbatim (Wayback replay URLs are not collapsed). Observations of one locator
   are ordered by `retrieved_at_real` as UTC instants (ties of the same hash use
   the smallest `retrieval_id` as evidence). Two consecutive observations whose
   `raw_source_versions` states differ yield one `observed_hash_change` edge
   carrying both `raw_source_id`s and the `retrieval_id`/UTC time of each
   endpoint, so `A -> B -> A` yields two edges and `A -> A` yields none. The edge
   records that the project acquired two different payloads; it is not a
   publisher revision, so `source_version_relation = unknown` until versioned
   publisher evidence exists. Two different hashes at the same UTC instant are
   recorded as an `UNRESOLVED_OBSERVATION_ORDER` blocker; no edge enters, leaves,
   or bridges across that instant. An observation whose state has no certified
   `raw_source_versions` row (for example a disputed archive state) also breaks
   the chain; edges resume between later consecutive certified observations.
   This chain-break sub-rule was proposed during implementation and approved
   separately by the PI on 2026-11-27 (decision log entry
   `m1_c3_source_revision_edges_uncertified_state_chain_break_approval_20261127`). Completeness is checked by re-deriving the expected edges from the
   locked `retrievals` and `raw_source_versions` tables.
