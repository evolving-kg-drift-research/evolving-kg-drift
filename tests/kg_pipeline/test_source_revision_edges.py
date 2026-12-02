from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import yaml

from kg_pipeline.gates import validate_stage_4_4_gate
from kg_pipeline.hashing import sha256_json
from kg_pipeline.inventory import derive_source_revision_edges, run_inventory
from kg_pipeline.run import get_run_dir, init_run
from kg_pipeline.storage import write_parquet_immutable

RUN_ID = "revision_edges_run"
URL = "https://vnexpress.net/story.html"


def _s44_003(report: dict) -> dict:
    return next(c for c in report["checks"] if c["check_id"] == "S44-003")


def _setup(repo: Path, blob_writer, observations: list[tuple]) -> dict[str, str]:
    """observations: (blob label, final_url, retrieved_at_real[, extra log fields]). Returns label -> sha256."""
    (repo / "config").mkdir(parents=True)
    (repo / "config" / "sources.yaml").write_text(
        yaml.safe_dump(
            {
                "source_registry_version": "1.0.0",
                "sources": {
                    "vnexpress_sohoa": {
                        "source_id": "vnexpress_sohoa",
                        "name": "VnExpress So Hoa",
                        "domain": "vnexpress.net",
                        "source_type": "news",
                        "rss": "https://vnexpress.net/rss/so-hoa.rss",
                        "enabled": True,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    hashes = {label: blob_writer(repo, f"Payload state {label}.")[1] for label in sorted({o[0] for o in observations})}
    log_path = repo / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True)
    log_path.write_text(
        "".join(
            json.dumps(
                {
                    "event_id": f"fetch-{label}-{at}",
                    "status": "SUCCESS",
                    "payload_sha256": hashes[label],
                    "source_id": "vnexpress_sohoa",
                    "final_url": url,
                    "retrieved_at_real": at,
                    **(extra[0] if extra else {}),
                }
            )
            + "\n"
            for label, url, at, *extra in observations
        ),
        encoding="utf-8",
    )
    init_run(repo, RUN_ID, mode="inventory")
    run_inventory(repo, RUN_ID, verify_inputs=False)
    return hashes


def _tables(repo: Path) -> tuple[list[dict], list[dict], list[dict]]:
    tables = get_run_dir(repo, RUN_ID) / "tables"
    return tuple(pq.read_table(tables / f"{n}.parquet").to_pylist() for n in ("source_revision_edges", "retrievals", "raw_source_versions"))


# A -> B -> A, with a +07:00 offset so naive string ordering would be wrong.
ABA = [
    ("A", URL, "2026-09-07T04:00:00+00:00"),
    ("B", URL, "2026-09-07T12:00:00+07:00"),  # 05:00Z
    ("A", URL, "2026-09-07T06:00:00Z"),
]


def test_a_b_a_yields_two_directed_edges_and_validator_catches_missing_edge(tmp_path, blob_writer):
    hashes = _setup(tmp_path, blob_writer, ABA)
    run_dir = get_run_dir(tmp_path, RUN_ID)
    edges, retrievals, rsv = _tables(tmp_path)
    state = {row["content_hash_sha256"]: row["raw_source_id"] for row in rsv}
    time_of = {row["retrieval_id"]: row["retrieved_at_real"] for row in retrievals}

    ordered = sorted(edges, key=lambda e: e["from_retrieved_at_real"])
    assert [(e["from_content_hash_sha256"], e["to_content_hash_sha256"]) for e in ordered] == [
        (hashes["A"], hashes["B"]),
        (hashes["B"], hashes["A"]),
    ]
    assert [(e["from_raw_source_id"], e["to_raw_source_id"]) for e in ordered] == [
        (state[hashes["A"]], state[hashes["B"]]),
        (state[hashes["B"]], state[hashes["A"]]),
    ]
    assert [(time_of[e["from_retrieval_id"]], time_of[e["to_retrieval_id"]]) for e in ordered] == [
        ("2026-09-07T04:00:00+00:00", "2026-09-07T12:00:00+07:00"),
        ("2026-09-07T12:00:00+07:00", "2026-09-07T06:00:00Z"),
    ]
    assert {e["edge_type"] for e in edges} == {"observed_hash_change"}
    assert {e["source_version_relation"] for e in edges} == {"unknown"}
    assert {e["rule_version"] for e in edges} == {"observed_hash_change_v1"}

    clean = validate_stage_4_4_gate(tmp_path, RUN_ID)
    assert _s44_003(clean)["status"] == "PASS", _s44_003(clean)["detail"]
    stage = yaml.safe_load((run_dir / "reports" / "inventory_manifest.yaml").read_text(encoding="utf-8"))
    assert "reports/source_revision_edges_manifest.json" in [ref["path"] for ref in stage["output_manifests"]]
    assert "tables/source_revision_edges.parquet" in [ref["path"] for ref in stage["output_artifacts"]]

    # Replay is deterministic and reuses the immutable table.
    edge_path = run_dir / "tables" / "source_revision_edges.parquet"
    manifest_path = run_dir / "reports" / "source_revision_edges_manifest.json"
    edge_bytes, manifest_bytes = edge_path.read_bytes(), manifest_path.read_bytes()
    assert run_inventory(tmp_path, RUN_ID, verify_inputs=False)["table_write_statuses"]["source_revision_edges"] == "REUSED"
    assert (edge_path.read_bytes(), manifest_path.read_bytes()) == (edge_bytes, manifest_bytes)

    # Empty table no longer passes when transitions exist.
    empty = _s44_003(validate_stage_4_4_gate(tmp_path, RUN_ID, revision_edges=[]))
    assert empty["status"] == "FAIL" and "missing revision edge" in empty["detail"]

    # Endpoint evidence: swap the from-retrieval of one edge for the other A observation.
    forged = [dict(ordered[0], from_retrieval_id=ordered[1]["to_retrieval_id"]), ordered[1]]
    forged_check = _s44_003(validate_stage_4_4_gate(tmp_path, RUN_ID, revision_edges=forged))
    assert forged_check["status"] == "FAIL"
    assert "from retrieval evidence does not match" in forged_check["detail"]

    # Drop the B -> A edge, reseal the table and every manifest reference: completeness still fails.
    sidecar = edge_path.with_suffix(".parquet.manifest.json")
    edge_path.unlink()
    sidecar.unlink()
    resealed = write_parquet_immutable(edge_path, "source_revision_edges", [ordered[0]])
    manifest = json.loads(manifest_bytes)
    manifest.pop("semantic_sha256")
    manifest["edge_count"] = 1
    manifest["output_table"] = {
        **manifest["output_table"],
        "row_count": 1,
        "semantic_sha256": resealed["semantic_sha256"],
        "physical_sha256": resealed["physical_sha256_computed_at_real"],
    }
    manifest["semantic_sha256"] = sha256_json(manifest)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    dropped = _s44_003(validate_stage_4_4_gate(tmp_path, RUN_ID))
    assert dropped["status"] == "FAIL"
    assert f"missing revision edge {ordered[1]['revision_edge_id']}" in dropped["detail"]
    assert "sha256 mismatch" not in dropped["detail"]

    # Required manifest missing -> FAIL; a historical run without the producer -> GAP_NO_PRODUCER.
    manifest_path.unlink()
    assert _s44_003(validate_stage_4_4_gate(tmp_path, RUN_ID))["status"] == "FAIL"
    stage_path = run_dir / "reports" / "inventory_manifest.yaml"
    stage["output_manifests"] = []
    stage_path.write_text(yaml.safe_dump(stage), encoding="utf-8")
    assert _s44_003(validate_stage_4_4_gate(tmp_path, RUN_ID))["status"] == "GAP_NO_PRODUCER"


def test_same_hash_other_url_and_repeated_fetch_give_valid_empty_table(tmp_path, blob_writer):
    _setup(
        tmp_path,
        blob_writer,
        [
            ("A", URL, "2026-09-07T04:00:00+00:00"),
            ("A", URL, "2026-09-07T05:00:00+00:00"),  # A -> A: no edge
            ("A", "https://vnexpress.net/mirror.html", "2026-09-07T04:30:00+00:00"),  # other locator
        ],
    )
    edges, retrievals, rsv = _tables(tmp_path)
    assert len(rsv) == 2 and sum(r["strict_source_input_eligible"] for r in retrievals) == 3
    assert edges == []
    check = _s44_003(validate_stage_4_4_gate(tmp_path, RUN_ID))
    assert check["status"] == "PASS", check["detail"]
    manifest = json.loads((get_run_dir(tmp_path, RUN_ID) / "reports" / "source_revision_edges_manifest.json").read_text())
    assert (manifest["strict_observation_count"], manifest["edge_count"], manifest["unresolved_order_issue_ids"]) == (3, 0, [])


def test_two_hashes_at_same_instant_are_unresolved_and_never_bridged(tmp_path, blob_writer):
    _setup(
        tmp_path,
        blob_writer,
        [
            ("A", URL, "2026-09-07T01:00:00+00:00"),
            ("A", URL, "2026-09-07T02:00:00+00:00"),
            ("B", URL, "2026-09-07T09:00:00+07:00"),  # same UTC instant as the A above
            ("B", URL, "2026-09-07T03:00:00+00:00"),
        ],
    )
    edges, _, _ = _tables(tmp_path)
    assert edges == []  # no A -> B across the tie
    ledger = pq.read_table(get_run_dir(tmp_path, RUN_ID) / "tables" / "missing_coverage_ledger.parquet").to_pylist()
    ties = [row for row in ledger if row["issue_type"] == "UNRESOLVED_OBSERVATION_ORDER"]
    assert len(ties) == 1 and ties[0]["blocks_strict_input"] is True
    report = validate_stage_4_4_gate(tmp_path, RUN_ID)
    assert _s44_003(report)["status"] == "BLOCKED"
    assert report["status"] != "PASS"


def test_hand_written_answer_chain_breaks_at_disputed_state_and_resumes(tmp_path, blob_writer):
    """A -> B -> C -> D at one locator; B is strict but withheld for an archive_datetime conflict.

    Hand-written answer (not produced by derive_source_revision_edges): exactly one edge C -> D.
    A -> C would be a bridge across the observed B; no edge at all would mean the chain never resumed.
    C and D each have two retrievals of the same hash at the same UTC instant, so each endpoint must
    cite the smaller retrieval_id.
    """
    hashes = _setup(
        tmp_path,
        blob_writer,
        [
            ("A", URL, "2026-09-07T01:00:00+00:00"),
            ("B", URL, "2026-09-07T02:00:00+00:00", {"archive_datetime": "2026-01-01T00:00:00+00:00"}),
            ("B", URL, "2026-09-07T03:00:00+00:00", {"archive_datetime": "2026-02-01T00:00:00+00:00"}),
            ("C", URL, "2026-09-07T04:00:00+00:00"),
            ("C", URL, "2026-09-07T11:00:00+07:00"),  # same instant, same hash as the C above
            ("D", URL, "2026-09-07T05:00:00+00:00"),
            ("D", URL, "2026-09-07T12:00:00+07:00"),  # same instant, same hash as the D above
        ],
    )
    run_dir = get_run_dir(tmp_path, RUN_ID)
    edges, retrievals, rsv = _tables(tmp_path)
    ledger = pq.read_table(run_dir / "tables" / "missing_coverage_ledger.parquet").to_pylist()

    # Fixture preconditions: B was observed strictly but has no certified state.
    strict_by_hash: dict[str, list[dict]] = {}
    for row in retrievals:
        assert row["strict_source_input_eligible"] is True
        strict_by_hash.setdefault(row["raw_blob_sha256"], []).append(row)
    assert {label: len(strict_by_hash[h]) for label, h in hashes.items()} == {"A": 1, "B": 2, "C": 2, "D": 2}
    state = {row["content_hash_sha256"]: row["raw_source_id"] for row in rsv}
    assert set(state) == {hashes["A"], hashes["C"], hashes["D"]}
    assert any(row["issue_type"] == "CONFLICTING_ARCHIVE_DATETIME" for row in ledger)

    expected = {
        "rule_version": "observed_hash_change_v1",
        "edge_type": "observed_hash_change",
        "source_version_relation": "unknown",
        "source_id": "vnexpress_sohoa",
        "locator_url": URL,
        "from_raw_source_id": state[hashes["C"]],
        "to_raw_source_id": state[hashes["D"]],
        "from_content_hash_sha256": hashes["C"],
        "to_content_hash_sha256": hashes["D"],
        "from_retrieval_id": min(row["retrieval_id"] for row in strict_by_hash[hashes["C"]]),
        "to_retrieval_id": min(row["retrieval_id"] for row in strict_by_hash[hashes["D"]]),
        "from_retrieved_at_real": "2026-09-07T04:00:00+00:00",
        "to_retrieved_at_real": "2026-09-07T05:00:00+00:00",
    }
    assert len(edges) == 1
    assert {key: edges[0][key] for key in expected} == expected
    assert _s44_003(validate_stage_4_4_gate(tmp_path, RUN_ID))["status"] == "PASS"


def test_rerun_on_identical_bytes_gives_identical_ids_table_and_hashes(tmp_path, blob_writer):
    first_repo, second_repo = tmp_path / "first", tmp_path / "second"
    _setup(first_repo, blob_writer, ABA)
    _setup(second_repo, blob_writer, ABA)

    def artifacts(repo: Path) -> tuple:
        run_dir = get_run_dir(repo, RUN_ID)
        edge_path = run_dir / "tables" / "source_revision_edges.parquet"
        sidecar = json.loads(edge_path.with_suffix(".parquet.manifest.json").read_text(encoding="utf-8"))
        manifest = json.loads((run_dir / "reports" / "source_revision_edges_manifest.json").read_text(encoding="utf-8"))
        return (
            pq.read_table(edge_path).to_pylist(),
            sidecar["semantic_sha256"],
            sidecar["physical_sha256_computed_at_real"],
            manifest,
        )

    assert artifacts(first_repo) == artifacts(second_repo)
    assert len(artifacts(first_repo)[0]) == 2


def test_reordered_log_changes_evidence_ids_but_not_transitions(tmp_path, blob_writer):
    forward_repo, reverse_repo = tmp_path / "forward", tmp_path / "reverse"
    _setup(forward_repo, blob_writer, ABA)
    _setup(reverse_repo, blob_writer, list(reversed(ABA)))
    forward_edges, forward_retrievals, rsv = _tables(forward_repo)

    # Pure function: permuted rows of the same evidence give identical output.
    assert derive_source_revision_edges(list(reversed(forward_retrievals)), list(reversed(rsv))) == derive_source_revision_edges(
        forward_retrievals, rsv
    )

    # Reordered log = different evidence (retrieval_id binds line position and evidence file hash).
    def transitions(rows: list[dict]) -> list[tuple]:
        keys = ("locator_url", "from_raw_source_id", "to_raw_source_id", "from_content_hash_sha256",
                "to_content_hash_sha256", "from_retrieved_at_real", "to_retrieved_at_real")
        return sorted(tuple(row[k] for k in keys) for row in rows)

    reverse_edges, reverse_retrievals, _ = _tables(reverse_repo)
    assert transitions(reverse_edges) == transitions(forward_edges)
    # The A lines swap positions; the middle B line keeps its position, so only A ids change.
    assert {r["retrieval_id"] for r in reverse_retrievals} != {r["retrieval_id"] for r in forward_retrievals}
    assert sorted(e["from_retrieval_id"] for e in reverse_edges) != sorted(e["from_retrieval_id"] for e in forward_edges)

    # Every cited id resolves to a strict retrieval of that endpoint's hash and UTC time in its own run.
    for edges, retrievals in ((forward_edges, forward_retrievals), (reverse_edges, reverse_retrievals)):
        by_id = {r["retrieval_id"]: r for r in retrievals}
        for edge in edges:
            for side in ("from", "to"):
                retrieval = by_id[edge[f"{side}_retrieval_id"]]
                assert retrieval["strict_source_input_eligible"] is True
                assert retrieval["raw_blob_sha256"] == edge[f"{side}_content_hash_sha256"]
                assert datetime.fromisoformat(retrieval["retrieved_at_real"].replace("Z", "+00:00")).astimezone(
                    timezone.utc
                ).isoformat() == edge[f"{side}_retrieved_at_real"]
    assert _s44_003(validate_stage_4_4_gate(reverse_repo, RUN_ID))["status"] == "PASS"


def test_outcome_barrier_and_reclassified_http_200(tmp_path, blob_writer):
    import pyarrow as pa

    review = tmp_path / "data/stage_4_4_runs/stage4_4_final_canonical_v2/reclassification_decisions.parquet"
    review.parent.mkdir(parents=True)
    pq.write_table(pa.table({"acquisition_event_id": ["soft"]}), review)
    events = [
        ("A", URL, "2026-09-07T01:00:00Z"),
        ("B", URL, "2026-09-07T02:00:00Z", {"status": "FAILURE"}),
        ("C", URL, "2026-09-07T03:00:00Z"),
        ("B", URL + "2", "2026-09-07T04:00:00Z"),
        ("D", URL, "2026-09-07T05:00:00Z", {"acquisition_event_id": "soft", "http_status": 200}),
        ("E", URL, "2026-09-07T06:00:00Z", {"status": None}),
    ]
    hashes = _setup(tmp_path, blob_writer, events)
    edges, retrievals, states = _tables(tmp_path)
    assert not edges and len(retrievals) == 6
    assert {(s["url"], s["content_hash_sha256"]) for s in states} == {
        (URL, hashes["A"]), (URL, hashes["C"]), (URL + "2", hashes["B"])
    }
    blocked = {r["provenance_status"] for r in retrievals if not r["strict_source_input_eligible"]}
    assert blocked == {"acquisition_success_v3:" + reason for reason in
                       ("FAILURE_OR_CONFLICT", "SOFT404_CANONICAL_V2", "MISSING_OUTCOME_EVIDENCE")}
