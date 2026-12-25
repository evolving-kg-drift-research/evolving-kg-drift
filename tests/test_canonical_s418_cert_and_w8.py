"""Lightweight unit tests for canonical_s418 adapter, descriptive G2 certifier, W7 builder, and W8 fail-closed checks."""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

try:
    import pandas as pd  # type: ignore[import-untyped]

    _USING_REAL_PANDAS = True
except ModuleNotFoundError:
    _USING_REAL_PANDAS = False

    class _TestOnlyDataFrame:
        """Minimal test-local DataFrame shim used only when pandas is absent in Python 3.12."""

        def __init__(self, columns: list[str] | None = None) -> None:
            self.columns = list(columns or [])
            self.empty = True

        def to_parquet(self, path: Path, index: bool = False) -> None:  # noqa: ARG002
            schema = pa.schema([(c, pa.string()) for c in self.columns])
            pq.write_table(pa.Table.from_pylist([], schema=schema), path)

    pd = types.SimpleNamespace(DataFrame=_TestOnlyDataFrame)  # type: ignore[assignment]
    sys.modules["pandas"] = pd  # type: ignore[assignment]

from kg_pipeline.canonical_m1_adapter import (  # noqa: E402
    EXPECTED_SNAPSHOT_IDS,
    load_canonical_s418_cutoffs,
    load_canonical_s418_snapshots,
    validate_and_resolve_s412_fact_versions,
    validate_canonical_s418_layout,
)
from kg_pipeline.hashing import sha256_file, sha256_json  # noqa: E402
from scripts import build_w7_freeze_manifest, certify_m1_s418_descriptive_g2, run_w8_locked  # noqa: E402
from src.experiments import prod_m2_m3_m4  # noqa: E402

if not _USING_REAL_PANDAS:
    sys.modules.pop("pandas", None)

REGISTER_COLS = list(certify_m1_s418_descriptive_g2.REQUIRED_REGISTER_COLUMNS)
ADJ_COLS = list(certify_m1_s418_descriptive_g2.REQUIRED_ADJ_COLUMNS)


def _sample_r2_identity(i: int) -> tuple[str, str, str]:
    """Mimic real mixed G2-R2 pool/source_id/r2_id naming (A/B + C/D/E/F)."""
    if i <= 28:
        return ("A" if i % 2 else "B"), f"POOL_{'A' if i % 2 else 'B'}_{i:03d}", f"R2_{i:03d}"
    if i <= 34:
        return "C", f"cand_{i}", f"02_C__{i:03d}"
    if i <= 42:
        return "D", f"fv__{i:04x}", f"03_D__{i:03d}"
    if i <= 50:
        return "E", f"bv_{i:04x}", f"04_E_{i:03d}"
    return "F", f"logical_fact_id_v2__{i:04x}", f"05_F_{i:03d}"


def _make_canonical_m1_fixture(base: Path, *, stable_tail: bool = False) -> dict[str, str]:
    """Create a tiny synthetic canonical_s418 layout with T01..T10 snapshots and valid root hash chain."""
    m1_dir = base / "m1_canon"
    m1_dir.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}
    dm_snaps = []
    parity_snaps = []
    total_edges = 0

    for idx, sid in enumerate(EXPECTED_SNAPSHOT_IDS, start=1):
        sdir = m1_dir / "canonical" / sid
        sdir.mkdir(parents=True, exist_ok=True)
        edge_rows = [
            {
                "schema_version": "2.0.0",
                "edge_id": f"e_{sid}_1",
                "subject_id": "ent_a",
                "relation_id": "rel_1",
                "object_id": "ent_b",
                "snapshot_id": sid,
            },
            {
                "schema_version": "2.0.0",
                "edge_id": f"e_{sid}_2",
                "subject_id": "ent_b",
                "relation_id": "rel_2",
                "object_id": "ent_c" if stable_tail else f"ent_c_{idx}",
                "snapshot_id": sid,
            },
        ]
        edge_path = sdir / "snapshot_edges.parquet"
        pq.write_table(pa.Table.from_pylist(edge_rows), edge_path)
        sup_path = sdir / "snapshot_edge_support.parquet"
        pq.write_table(pa.Table.from_pylist([{"edge_id": f"e_{sid}_1", "support_count": 1}]), sup_path)

        rel_edges = f"canonical/{sid}/snapshot_edges.parquet"
        rel_sup = f"canonical/{sid}/snapshot_edge_support.parquet"
        hashes[rel_edges] = sha256_file(edge_path)
        hashes[rel_sup] = sha256_file(sup_path)
        dm_snaps.append(
            {
                "snapshot_id": sid,
                "cutoff": f"2025-04-{idx + 10:02d}T16:59:59.999999+00:00",
                "edge_count": len(edge_rows),
                "edges": rel_edges,
            }
        )
        parity_snaps.append({"snapshot_id": sid, "status": "PASS", "edges": len(edge_rows)})
        total_edges += len(edge_rows)

    s417_sha = "2" * 64
    dm = {
        "hashes": dict(hashes),
        "s417_manifest_sha256": s417_sha,
        "snapshots": dm_snaps,
    }
    dm_path = m1_dir / "canonical_dataset_manifest.json"
    dm_path.write_text(json.dumps(dm, indent=2), encoding="utf-8")
    dataset_sha = sha256_file(dm_path)

    parity = {"status": "PASS", "edges": total_edges, "snapshots": parity_snaps}
    parity_path = m1_dir / "parity_report.json"
    parity_path.write_text(json.dumps(parity, indent=2), encoding="utf-8")
    parity_sha = sha256_file(parity_path)

    manifest_hashes = dict(hashes)
    manifest_hashes["canonical_dataset_manifest.json"] = dataset_sha
    manifest_hashes["parity_report.json"] = parity_sha
    manifest = {
        "protocol_version": "v1-draft",
        "git": {"commit": "e5b9a705", "dirty_state": False},
        "artifacts": {"hashes": manifest_hashes},
        "bindings": {"dataset_sha256": dataset_sha, "s417_manifest_sha256": s417_sha},
        "inputs": {"snapshot_hash": dataset_sha, "data_hash": s417_sha},
    }
    manifest_path = m1_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "m1_dir": str(m1_dir),
        "manifest_sha256": sha256_file(manifest_path),
        "dataset_sha256": dataset_sha,
        "s417_sha256": s417_sha,
    }


def _make_s412_fixture(
    base: Path,
    m1_dir: Path,
    *,
    fv_rows: list[dict[str, object]] | None = None,
    s412_dirty: bool = True,
) -> Path:
    """Create a synthetic S412 dir and pin its manifest/facts hashes in s418 manifest bindings."""
    s412_dir = base / "s412"
    s412_dir.mkdir(parents=True, exist_ok=True)
    rows = (
        [
            {
                "fact_version_id": "fv_1",
                "evidence_observed_at": "2025-04-10T00:00:00+00:00",
                "revision_type": "FIRST_ASSERTION",
                "assertion_status": "ASSERTED",
                "valid_to": "",
                "supersedes_version_id": "",
            },
            {
                "fact_version_id": "fv_2",
                "evidence_observed_at": "2025-04-11T00:00:00+00:00",
                "revision_type": "CORROBORATION",
                "assertion_status": "ASSERTED",
                "valid_to": "",
                "supersedes_version_id": "",
            },
        ]
        if fv_rows is None
        else fv_rows
    )
    fv_path = s412_dir / "fact_versions.parquet"
    schema = pa.schema(
        [
            ("fact_version_id", pa.string()),
            ("evidence_observed_at", pa.string()),
            ("revision_type", pa.string()),
            ("assertion_status", pa.string()),
            ("valid_to", pa.string()),
            ("supersedes_version_id", pa.string()),
        ]
    )
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), fv_path)
    fv_sha = sha256_file(fv_path)
    s412_manifest = {
        "git": {"dirty_state": s412_dirty},
        "config": {"corroboration_model": "D15_append_only_no_supersede"},
        "artifacts": {"hashes": {"fact_versions.parquet": fv_sha}},
    }
    s412_m_path = s412_dir / "manifest.json"
    s412_m_path.write_text(json.dumps(s412_manifest, indent=2), encoding="utf-8")
    s412_m_sha = sha256_file(s412_m_path)

    s418_m_path = m1_dir / "manifest.json"
    s418_m = json.loads(s418_m_path.read_text(encoding="utf-8"))
    s418_m["bindings"]["s412_manifest_sha256"] = s412_m_sha
    s418_m["bindings"]["facts_sha256"] = fv_sha
    s418_m_path.write_text(json.dumps(s418_m, indent=2), encoding="utf-8")
    return s412_dir


def _write_g2_fixtures(
    base: Path,
    *,
    register_status: str = "AGREED",
    first_case_ids: str = "CASE-001",
    adj_rows: list[dict[str, str]] | None = None,
    adj_status: str = "DECIDED",
    adj_r2_id: str = "R2_001",
    blind_confirmed: bool = True,
    agreement_sha: str = "a" * 64,
    amendment_status: str = "APPROVED",
    g1_status: str = "PASS",
    g1_manifest_sha: str,
) -> dict[str, Path]:
    tmpl = base / "REGISTER_54_TEMPLATE.csv"
    reg = base / "REGISTER_54.csv"
    with (
        tmpl.open("w", encoding="utf-8", newline="") as ft,
        reg.open("w", encoding="utf-8", newline="") as fr,
    ):
        wt = csv.DictWriter(ft, fieldnames=REGISTER_COLS)
        wr = csv.DictWriter(fr, fieldnames=REGISTER_COLS)
        wt.writeheader()
        wr.writeheader()
        for i in range(1, 55):
            pool, source_id, r2_id = _sample_r2_identity(i)
            wt.writerow(
                {
                    "pool": pool,
                    "source_id": source_id,
                    "r2_id": r2_id,
                    "r1_ref": "",
                    "r2_ref": "",
                    "status": "",
                    "case_ids": "",
                    "reviewer": "",
                    "reviewed_at": "",
                }
            )
            st = register_status if i > 1 else ("ADJUDICATED" if register_status == "AGREED" else register_status)
            wr.writerow(
                {
                    "pool": pool,
                    "source_id": source_id,
                    "r2_id": r2_id,
                    "r1_ref": f"r1:{i}",
                    "r2_ref": f"r2:{i}",
                    "status": st,
                    "case_ids": first_case_ids if i == 1 else "",
                    "reviewer": "rev_a",
                    "reviewed_at": "2026-12-25T10:00:00+07:00",
                }
            )

    adj = base / "ADJUDICATION.csv"
    default_adj = [
        {
            "case_id": "CASE-001",
            "r2_id": adj_r2_id,
            "field_or_triple": "triple_1",
            "r1_raw": "YES",
            "r2_raw": "NO",
            "r1_ref": "r1:1",
            "r2_ref": "r2:1",
            "evidence_ref": "ev:1",
            "rule_ref": "rule:1",
            "reason": "verified",
            "final_value": "YES",
            "status": adj_status,
            "adjudicator": "adj_1",
            "decided_at": "2026-12-25T11:00:00+07:00",
            "supersedes": "",
        }
    ]
    with adj.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=ADJ_COLS)
        w.writeheader()
        for row in (default_adj if adj_rows is None else adj_rows):
            w.writerow(row)

    sub = base / "r2_submission_manifest.json"
    sub.write_text(
        json.dumps(
            {
                "rater_id": "rater_r2",
                "blind_independence_confirmed": blind_confirmed,
                "pre_adjudication_agreement_sha256": agreement_sha,
            }
        ),
        encoding="utf-8",
    )

    g1 = base / "g1_cert.json"
    g1.write_text(
        json.dumps(
            {
                "gate": "G1",
                "status": g1_status,
                "evaluated_count": 10783,
                "evidence_hashes": {
                    "temporal_normal_sha256": "c" * 64,
                    "temporal_reverse_sha256": "c" * 64,
                    "s418_manifest_sha256": g1_manifest_sha,
                },
            }
        ),
        encoding="utf-8",
    )

    am_dir = base / "amendments"
    am_dir.mkdir(parents=True, exist_ok=True)
    am = am_dir / "AMEND-2026-013.yaml"
    am.write_text(
        yaml.safe_dump({"amendment_id": "AMEND-2026-013", "status": amendment_status}),
        encoding="utf-8",
    )
    return {"reg": reg, "tmpl": tmpl, "adj": adj, "sub": sub, "g1": g1, "am": am}


def _sign_cert(cert: dict[str, object]) -> dict[str, object]:
    semantic = {k: v for k, v in cert.items() if k not in ("evaluated_at_utc", "certificate_sha256")}
    out = dict(cert)
    out["evaluated_at_utc"] = "2026-12-25T12:00:00+00:00"
    out["certificate_sha256"] = sha256_json(semantic)
    return out


class TestCanonicalS418Adapter(unittest.TestCase):
    def test_valid_layout_loads_snapshots_and_cutoffs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            info = _make_canonical_m1_fixture(Path(td))
            m1_dir = Path(info["m1_dir"])
            summary = validate_canonical_s418_layout(m1_dir, verify_hashes=True)
            self.assertEqual(summary["snapshots_verified"], 10)
            self.assertEqual(summary["files_hash_verified"], 22)
            self.assertEqual(summary["total_edges"], 20)

            ds = load_canonical_s418_snapshots(m1_dir, verify_hashes=True)
            self.assertEqual(tuple(sorted(ds)), EXPECTED_SNAPSHOT_IDS)
            cutoffs = load_canonical_s418_cutoffs(m1_dir)
            self.assertEqual(cutoffs["T01"], "2025-04-11T16:59:59.999999+00:00")
            self.assertEqual(cutoffs["T10"], "2025-04-20T16:59:59.999999+00:00")

    def test_fail_closed_variants(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            m1_dir = Path(_make_canonical_m1_fixture(Path(td))["m1_dir"])
            parity_path = m1_dir / "parity_report.json"
            orig_parity = parity_path.read_text(encoding="utf-8")
            manifest_path = m1_dir / "manifest.json"
            orig_manifest = manifest_path.read_text(encoding="utf-8")

            # Missing parity report
            parity_path.unlink()
            with self.assertRaises(FileNotFoundError):
                validate_canonical_s418_layout(m1_dir)

            # Parity != PASS
            bad_parity = json.loads(orig_parity)
            bad_parity["status"] = "FAIL"
            parity_path.write_text(json.dumps(bad_parity), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_canonical_s418_layout(m1_dir)
            parity_path.write_text(orig_parity, encoding="utf-8")

            # Dirty manifest git state
            bad_m = json.loads(orig_manifest)
            bad_m["git"]["dirty_state"] = True
            manifest_path.write_text(json.dumps(bad_m), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_canonical_s418_layout(m1_dir)

            # bindings.dataset_sha256 mismatch
            bad_m = json.loads(orig_manifest)
            bad_m["bindings"]["dataset_sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(bad_m), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_canonical_s418_layout(m1_dir)

            # parity_report.json hash mismatch in manifest.artifacts.hashes
            bad_m = json.loads(orig_manifest)
            bad_m["artifacts"]["hashes"]["parity_report.json"] = "0" * 64
            manifest_path.write_text(json.dumps(bad_m), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_canonical_s418_layout(m1_dir)

            # s417_manifest_sha256 disagreement
            bad_m = json.loads(orig_manifest)
            bad_m["bindings"]["s417_manifest_sha256"] = "9" * 64
            manifest_path.write_text(json.dumps(bad_m), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_canonical_s418_layout(m1_dir)

            # Hash disagreement between manifest.json and canonical_dataset_manifest.json
            bad_m = json.loads(orig_manifest)
            bad_m["artifacts"]["hashes"]["canonical/T01/snapshot_edges.parquet"] = "0" * 64
            manifest_path.write_text(json.dumps(bad_m), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_canonical_s418_layout(m1_dir)

            # Row count mismatch (rewrite parquet + update all hashes)
            edge_p = m1_dir / "canonical" / "T01" / "snapshot_edges.parquet"
            pq.write_table(
                pa.Table.from_pylist(
                    [{"schema_version": "2.0.0", "edge_id": "e1", "subject_id": "a", "relation_id": "r", "object_id": "b", "snapshot_id": "T01"}]
                ),
                edge_p,
            )
            new_h = sha256_file(edge_p)
            dm_p = m1_dir / "canonical_dataset_manifest.json"
            dm_doc = json.loads(dm_p.read_text(encoding="utf-8"))
            dm_doc["hashes"]["canonical/T01/snapshot_edges.parquet"] = new_h
            dm_p.write_text(json.dumps(dm_doc), encoding="utf-8")
            new_dm_h = sha256_file(dm_p)
            m_doc = json.loads(orig_manifest)
            m_doc["artifacts"]["hashes"]["canonical/T01/snapshot_edges.parquet"] = new_h
            m_doc["artifacts"]["hashes"]["canonical_dataset_manifest.json"] = new_dm_h
            m_doc["bindings"]["dataset_sha256"] = new_dm_h
            manifest_path.write_text(json.dumps(m_doc), encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_canonical_s418_layout(m1_dir)

    def test_s412_fact_versions_double_hash_pin_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            info = _make_canonical_m1_fixture(base)
            m1_dir = Path(info["m1_dir"])
            s412_dir = _make_s412_fixture(base, m1_dir, s412_dirty=True)
            meta = validate_and_resolve_s412_fact_versions(m1_dir, s412_dir)
            self.assertEqual(meta["row_count"], 2)
            self.assertEqual(meta["null_evidence_observed_at"], 0)
            self.assertIs(meta["s412_dirty_state"], True)
            self.assertIs(meta["s418_dirty_state"], False)
            self.assertEqual(meta["m3_auditor_real_data_limit"], "RETAIN_OR_ABSTAIN_ONLY_NO_REPLACE_DECAY")

            # Tampered s412/manifest.json
            m_p = s412_dir / "manifest.json"
            orig_s412_m = m_p.read_text(encoding="utf-8")
            m_p.write_text(orig_s412_m + "\n", encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_and_resolve_s412_fact_versions(m1_dir, s412_dir)
            m_p.write_text(orig_s412_m, encoding="utf-8")

            # Mismatched bindings.facts_sha256 in s418 manifest
            s418_m_p = m1_dir / "manifest.json"
            orig_s418_m = s418_m_p.read_text(encoding="utf-8")
            bad_s418 = json.loads(orig_s418_m)
            bad_s418["bindings"]["facts_sha256"] = "0" * 64
            s418_m_p.write_text(json.dumps(bad_s418), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_and_resolve_s412_fact_versions(m1_dir, s412_dir)
            s418_m_p.write_text(orig_s418_m, encoding="utf-8")

            # Dirty s418 manifest rejected
            bad_s418 = json.loads(orig_s418_m)
            bad_s418["git"]["dirty_state"] = True
            s418_m_p.write_text(json.dumps(bad_s418), encoding="utf-8")
            with self.assertRaises(PermissionError):
                validate_and_resolve_s412_fact_versions(m1_dir, s412_dir)
            s418_m_p.write_text(orig_s418_m, encoding="utf-8")

        # Null evidence_observed_at fails closed
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            info = _make_canonical_m1_fixture(base)
            m1_dir = Path(info["m1_dir"])
            s412_null = _make_s412_fixture(
                base,
                m1_dir,
                fv_rows=[
                    {
                        "fact_version_id": "fv_1",
                        "evidence_observed_at": "",
                        "revision_type": "FIRST_ASSERTION",
                        "assertion_status": "ASSERTED",
                        "valid_to": "",
                        "supersedes_version_id": "",
                    }
                ],
            )
            with self.assertRaises(ValueError):
                validate_and_resolve_s412_fact_versions(m1_dir, s412_null)

        # Empty fact_versions fails closed
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            info = _make_canonical_m1_fixture(base)
            m1_dir = Path(info["m1_dir"])
            s412_empty = _make_s412_fixture(base, m1_dir, fv_rows=[])
            with self.assertRaises(ValueError):
                validate_and_resolve_s412_fact_versions(m1_dir, s412_empty)


class TestDescriptiveG2Certifier(unittest.TestCase):
    def _run_cert(
        self,
        base: Path,
        m1_info: dict[str, str],
        g2: dict[str, Path],
        *,
        use_template: bool = True,
    ) -> dict[str, object]:
        with mock.patch.object(certify_m1_s418_descriptive_g2, "audit_machine_contract", return_value={"status": "PASS"}):
            return certify_m1_s418_descriptive_g2.certify_s418_descriptive_g2(
                repo_root=base,
                m1_dir=Path(m1_info["m1_dir"]),
                g1_cert_path=g2["g1"],
                register_csv=g2["reg"],
                adjudication_csv=g2["adj"],
                r2_submission_manifest=g2["sub"],
                amendment_path=g2["am"],
                locked_register_template=(g2["tmpl"] if use_template else None),
            )

    def test_pass_with_descriptive_g2_and_supersedes_chain(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            info = _make_canonical_m1_fixture(base)
            supersede_rows = [
                {
                    "case_id": "CASE-000",
                    "r2_id": "R2_001",
                    "field_or_triple": "triple_1",
                    "r1_raw": "YES",
                    "r2_raw": "NO",
                    "r1_ref": "r1:1",
                    "r2_ref": "r2:1",
                    "evidence_ref": "",
                    "rule_ref": "",
                    "reason": "initial open",
                    "final_value": "",
                    "status": "OPEN",
                    "adjudicator": "",
                    "decided_at": "",
                    "supersedes": "",
                },
                {
                    "case_id": "CASE-001",
                    "r2_id": "R2_001",
                    "field_or_triple": "triple_1",
                    "r1_raw": "YES",
                    "r2_raw": "NO",
                    "r1_ref": "r1:1",
                    "r2_ref": "r2:1",
                    "evidence_ref": "ev:1",
                    "rule_ref": "rule:1",
                    "reason": "resolved",
                    "final_value": "YES",
                    "status": "DECIDED",
                    "adjudicator": "adj_1",
                    "decided_at": "2026-12-25T11:00:00+07:00",
                    "supersedes": "CASE-000",
                },
            ]
            g2 = _write_g2_fixtures(
                base,
                g1_manifest_sha=info["manifest_sha256"],
                first_case_ids="CASE-000",
                adj_rows=supersede_rows,
            )
            cert = self._run_cert(base, info, g2)
            self.assertEqual(cert["status"], "PASS_WITH_DESCRIPTIVE_G2")
            self.assertIs(cert["scientific_certified"], False)
            self.assertEqual(cert["blockers"], [])
            self.assertIn("g2_locked_register_template_sha256", cert["evidence_hashes"])
            semantic = {k: v for k, v in cert.items() if k not in ("evaluated_at_utc", "certificate_sha256")}
            self.assertEqual(cert["certificate_sha256"], sha256_json(semantic))

    def test_blocks_on_draft_g1_register_adj_linkage_and_submission(self) -> None:
        cases = [
            ("draft_amendment", {"amendment_status": "DRAFT_PENDING_OWNER_APPROVAL"}, "AMEND_2026_013_NOT_APPROVED"),
            ("g1_fail", {"g1_status": "FAIL"}, "G1_CERTIFICATE_INVALID"),
            ("reg_open", {"register_status": "OPEN"}, "G2_R2_REGISTER_INCOMPLETE"),
            ("adj_open", {"adj_status": "OPEN"}, "G2_R2_ADJUDICATION_INCOMPLETE"),
            ("missing_case_ids", {"first_case_ids": ""}, "G2_R2_REGISTER_INCOMPLETE"),
            ("dangling_case_ref", {"first_case_ids": "CASE-999"}, "G2_R2_ADJUDICATION_INCOMPLETE"),
            ("wrong_case_r2_id", {"adj_r2_id": "R2_002"}, "G2_R2_ADJUDICATION_INCOMPLETE"),
            (
                "dangling_supersedes",
                {
                    "adj_rows": [
                        {
                            "case_id": "CASE-001",
                            "r2_id": "R2_001",
                            "field_or_triple": "t",
                            "r1_raw": "a",
                            "r2_raw": "b",
                            "r1_ref": "r1:1",
                            "r2_ref": "r2:1",
                            "evidence_ref": "ev:1",
                            "rule_ref": "rule:1",
                            "reason": "x",
                            "final_value": "a",
                            "status": "DECIDED",
                            "adjudicator": "adj_1",
                            "decided_at": "2026-12-25T11:00:00+07:00",
                            "supersedes": "CASE-MISSING",
                        }
                    ]
                },
                "G2_R2_ADJUDICATION_INCOMPLETE",
            ),
            ("unblind", {"blind_confirmed": False}, "G2_R2_SUBMISSION_MANIFEST_INVALID"),
        ]
        for name, overrides, expected_blocker in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as td:
                base = Path(td)
                info = _make_canonical_m1_fixture(base)
                g2 = _write_g2_fixtures(base, g1_manifest_sha=info["manifest_sha256"], **overrides)
                cert = self._run_cert(base, info, g2)
                self.assertEqual(cert["status"], "BLOCKED")
                self.assertIs(cert["scientific_certified"], False)
                self.assertIn(expected_blocker, cert["blockers"])

    def test_blocks_on_swapped_template_and_missing_columns(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            info = _make_canonical_m1_fixture(base)
            g2 = _write_g2_fixtures(base, g1_manifest_sha=info["manifest_sha256"])
            # Mutate template identity for row 1
            text = g2["tmpl"].read_text(encoding="utf-8").replace("POOL_A_001", "POOL_SWAPPED_999")
            g2["tmpl"].write_text(text, encoding="utf-8")
            cert = self._run_cert(base, info, g2, use_template=True)
            self.assertEqual(cert["status"], "BLOCKED")
            self.assertIn("G2_R2_REGISTER_INCOMPLETE", cert["blockers"])

            # Missing required column in ADJUDICATION.csv
            g2_col = _write_g2_fixtures(base, g1_manifest_sha=info["manifest_sha256"])
            g2_col["adj"].write_text("case_id,status\nCASE-001,DECIDED\n", encoding="utf-8")
            cert2 = self._run_cert(base, info, g2_col, use_template=False)
            self.assertEqual(cert2["status"], "BLOCKED")
            self.assertIn("G2_R2_ADJUDICATION_INCOMPLETE", cert2["blockers"])

    def test_cli_exit_codes_and_no_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            info = _make_canonical_m1_fixture(base)
            g2_ok = _write_g2_fixtures(base, g1_manifest_sha=info["manifest_sha256"])
            out_json = base / "cert_out.json"
            with mock.patch.object(certify_m1_s418_descriptive_g2, "audit_machine_contract", return_value={"status": "PASS"}):
                rc_ok = certify_m1_s418_descriptive_g2.main(
                    [
                        "--repo-root", str(base),
                        "--m1-dir", info["m1_dir"],
                        "--g1-cert", str(g2_ok["g1"]),
                        "--register-csv", str(g2_ok["reg"]),
                        "--adjudication-csv", str(g2_ok["adj"]),
                        "--r2-submission-manifest", str(g2_ok["sub"]),
                        "--amendment", str(g2_ok["am"]),
                        "--locked-register-template", str(g2_ok["tmpl"]),
                        "--out-json", str(out_json),
                    ]
                )
                self.assertEqual(rc_ok, 0)
                self.assertTrue(out_json.is_file())
                with self.assertRaises(FileExistsError):
                    certify_m1_s418_descriptive_g2.main(
                        [
                            "--repo-root", str(base),
                            "--m1-dir", info["m1_dir"],
                            "--g1-cert", str(g2_ok["g1"]),
                            "--register-csv", str(g2_ok["reg"]),
                            "--adjudication-csv", str(g2_ok["adj"]),
                            "--r2-submission-manifest", str(g2_ok["sub"]),
                            "--amendment", str(g2_ok["am"]),
                            "--out-json", str(out_json),
                        ]
                    )
                g2_blk = _write_g2_fixtures(base, g1_manifest_sha=info["manifest_sha256"], amendment_status="DRAFT_PENDING_OWNER_APPROVAL")
                rc_blk = certify_m1_s418_descriptive_g2.main(
                    [
                        "--repo-root", str(base),
                        "--m1-dir", info["m1_dir"],
                        "--g1-cert", str(g2_blk["g1"]),
                        "--register-csv", str(g2_blk["reg"]),
                        "--adjudication-csv", str(g2_blk["adj"]),
                        "--r2-submission-manifest", str(g2_blk["sub"]),
                        "--amendment", str(g2_blk["am"]),
                    ]
                )
                self.assertEqual(rc_blk, 2)


class TestW8AndPipelineDescriptiveG2(unittest.TestCase):
    def _setup_mock_repo(self, base: Path, *, proto_ver: str = "v1.0-frozen", am_status: str = "APPROVED") -> dict[str, object]:
        (base / "configs").mkdir(parents=True, exist_ok=True)
        (base / "configs" / "protocol_v1.yaml").write_text(
            yaml.safe_dump({"protocol_version": proto_ver}), encoding="utf-8"
        )
        (base / "amendments").mkdir(parents=True, exist_ok=True)
        (base / "amendments" / "AMEND-2026-013.yaml").write_text(
            yaml.safe_dump({"amendment_id": "AMEND-2026-013", "status": am_status}), encoding="utf-8"
        )
        freeze = base / "w7_freeze.yaml"
        freeze.write_text(yaml.safe_dump({"protocol_version": proto_ver}), encoding="utf-8")
        info = _make_canonical_m1_fixture(base)
        cert_doc = _sign_cert(
            {
                "schema_version": "m1_s418_descriptive_g2_cert_v1",
                "mode": "production",
                "m1_layout": "canonical_s418",
                "status": "PASS_WITH_DESCRIPTIVE_G2",
                "scientific_certified": False,
                "g1_status": "PASS",
                "amendment_id": "AMEND-2026-013",
                "blockers": [],
            }
        )
        cert_path = base / "cert.json"
        cert_path.write_text(json.dumps(cert_doc), encoding="utf-8")
        return {"freeze": freeze, "cert_path": cert_path, "cert_doc": cert_doc, "m1_dir": Path(info["m1_dir"])}

    def test_loader_and_manifest_stamp_descriptive_g2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            ctx = self._setup_mock_repo(base, am_status="APPROVED")
            with self.assertRaises(PermissionError):
                prod_m2_m3_m4.load_snapshots_for_mode(
                    mode="production_certified",
                    repo_root=base,
                    dryrun_dir=ctx["m1_dir"],
                    cert_path=ctx["cert_path"],
                    m1_layout="canonical_s418",
                    allow_descriptive_g2=False,
                )
            with self.assertRaises(PermissionError):
                prod_m2_m3_m4.load_snapshots_for_mode(
                    mode="production_certified",
                    repo_root=base,
                    dryrun_dir=ctx["m1_dir"],
                    cert_path=ctx["cert_path"],
                    m1_layout="legacy",
                    allow_descriptive_g2=True,
                )
            tampered = dict(ctx["cert_doc"])
            tampered["scientific_certified"] = True
            t_path = base / "tampered.json"
            t_path.write_text(json.dumps(_sign_cert(tampered)), encoding="utf-8")
            with self.assertRaises(PermissionError):
                prod_m2_m3_m4.load_snapshots_for_mode(
                    mode="production_certified",
                    repo_root=base,
                    dryrun_dir=ctx["m1_dir"],
                    cert_path=t_path,
                    m1_layout="canonical_s418",
                    allow_descriptive_g2=True,
                )

            ds, fv, cert_bool = prod_m2_m3_m4.load_snapshots_for_mode(
                mode="production_certified",
                repo_root=base,
                dryrun_dir=ctx["m1_dir"],
                cert_path=ctx["cert_path"],
                m1_layout="canonical_s418",
                allow_descriptive_g2=True,
            )
            self.assertEqual(len(ds), 10)
            self.assertIsNone(fv)
            self.assertIs(cert_bool, False)

            cfg_p = base / "cfg.yaml"
            cfg_p.write_text(
                yaml.safe_dump(
                    {
                        "backbone": {"seeds": [13], "dimension": 4, "learning_rate": 0.01, "margin": 1.0, "main_epochs": 1},
                        "alignment": {
                            "cross_fit_folds": 2,
                            "require_all_folds_valid": False,
                            "max_orthogonality_error": 1e-6,
                            "min_rank_fraction": 0.9,
                            "max_gap": 1.0,
                            "max_relative_holdout_residual": 1.0,
                        },
                        "null_and_drift": {"pairs": [[13, 37]], "support_minimum": 1, "mad_epsilon": 1e-4, "mad_threshold": 0.5},
                        "m3_support": {"semantic_auditor": {"sed_threshold": 2.0}},
                        "m4_evaluation_and_stats": {"max_queries_per_head": 1, "wcb_draws": 9, "wcb_seed": 101},
                    }
                ),
                encoding="utf-8",
            )
            seen_cutoffs: dict[str, str] = {}
            seen_fv_path: list[Path | None] = []
            s412_dir = _make_s412_fixture(base, ctx["m1_dir"], s412_dirty=True)

            def _fake_m3(*args: object, **kwargs: object) -> dict[str, object]:
                seen_fv_path.append(args[1] if len(args) > 1 else None)  # type: ignore[arg-type]
                seen_cutoffs.update(kwargs.get("cutoffs_by_snapshot") or {})
                return {"audited_and_validated": 0, "inv01_cutoff_enforced": bool(seen_cutoffs)}

            fake_m2 = {
                "drift_df": pd.DataFrame(columns=["transition", "entity_id", "available", "sed_plus"]),
                "drift_by_epoch": {},
                "models": {},
                "models_by_epoch": {},
                "transition_g3": [],
                "positive_control": {},
                "positive_control_by_transition": {},
            }
            fake_m4 = {
                "panel_df": pd.DataFrame(),
                "panel_obs": 0,
                "H1_primary_sed_plus": {"status": "EMPTY_PANEL"},
                "H1_falsification_sym_pseudo_drift": {"status": "EMPTY_PANEL"},
                "H2_retrain_vs_frozen_seen_t1": {},
                "H3a_arm_c_vs_arm_b": {},
                "H1_LOTO": {},
            }
            with (
                mock.patch.object(prod_m2_m3_m4, "run_m2_backbone_and_drift", return_value=fake_m2),
                mock.patch.object(prod_m2_m3_m4, "run_m3_auditor", side_effect=_fake_m3),
                mock.patch.object(prod_m2_m3_m4, "run_m4_eval_and_stats", return_value=fake_m4),
                mock.patch.object(prod_m2_m3_m4, "_git_commit", return_value="deadbeef"),
                mock.patch.object(prod_m2_m3_m4, "_git_dirty_state", return_value=False),
            ):
                manifest = prod_m2_m3_m4.run_prod_m2_m3_m4(
                    mode="production_certified",
                    repo_root=base,
                    out_dir=base / "out",
                    config_path=cfg_p,
                    dryrun_dir=ctx["m1_dir"],
                    cert_path=ctx["cert_path"],
                    m1_layout="canonical_s418",
                    allow_descriptive_g2=True,
                    s412_dir=s412_dir,
                )
            self.assertEqual(manifest["scientific_certification"], "DESCRIPTIVE_G2_NO_THRESHOLD")
            self.assertEqual(manifest["access"]["state"], "locked")
            self.assertEqual(manifest["access"]["designation"], "locked_descriptive_g2")
            self.assertEqual(manifest["certificate_status"], "PASS_WITH_DESCRIPTIVE_G2")
            self.assertEqual(manifest["amendment_id"], "AMEND-2026-013")
            self.assertEqual(manifest["m1_layout"], "canonical_s418")
            self.assertEqual(seen_fv_path, [s412_dir / "fact_versions.parquet"])
            self.assertIs(manifest["m3_fact_versions_provenance"]["s412_dirty_state"], True)
            self.assertEqual(
                manifest["m3_fact_versions_provenance"]["m3_auditor_real_data_limit"],
                "RETAIN_OR_ABSTAIN_ONLY_NO_REPLACE_DECAY",
            )
            self.assertIn("T01", seen_cutoffs)

    def test_w8_locked_prerequisite_guards_strict_w7_and_default_epochs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            ctx = self._setup_mock_repo(base, am_status="DRAFT_PENDING_OWNER_APPROVAL")
            with self.assertRaises(PermissionError):
                run_w8_locked.assert_w8_locked_prerequisites(
                    repo_root=base,
                    freeze_manifest_path=ctx["freeze"],
                    cert_path=ctx["cert_path"],
                    m1_layout="canonical_s418",
                    allow_descriptive_g2=True,
                )

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            ctx = self._setup_mock_repo(base, proto_ver="v1-draft", am_status="APPROVED")
            with self.assertRaises(PermissionError):
                run_w8_locked.assert_w8_locked_prerequisites(
                    repo_root=base,
                    freeze_manifest_path=ctx["freeze"],
                    cert_path=ctx["cert_path"],
                    m1_layout="canonical_s418",
                    allow_descriptive_g2=True,
                )

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            ctx = self._setup_mock_repo(base, am_status="APPROVED")
            # Dirty tree rejected
            with mock.patch.object(run_w8_locked.subprocess, "check_output", return_value=" M dirty.py\n"):
                with self.assertRaises(PermissionError):
                    run_w8_locked.assert_w8_locked_prerequisites(
                        repo_root=base,
                        freeze_manifest_path=ctx["freeze"],
                        cert_path=ctx["cert_path"],
                        m1_layout="canonical_s418",
                        allow_descriptive_g2=True,
                    )

            # Missing protocol-v1-frozen tag rejected
            def _no_tag_co(cmd: list[str], **kw: object) -> str:
                if "status" in cmd:
                    return ""
                if "tag" in cmd:
                    return ""
                return "abc123\n"

            with mock.patch.object(run_w8_locked.subprocess, "check_output", side_effect=_no_tag_co):
                with self.assertRaises(PermissionError):
                    run_w8_locked.assert_w8_locked_prerequisites(
                        repo_root=base,
                        freeze_manifest_path=ctx["freeze"],
                        cert_path=ctx["cert_path"],
                        m1_layout="canonical_s418",
                        allow_descriptive_g2=True,
                    )

            # Clean tree + tag exists + strict verify_w7.py (NO --ci) -> succeeds & defaults to sensitivity_epochs=(400,)
            def _fake_co(cmd: list[str], **kw: object) -> str:
                if "status" in cmd:
                    return ""
                if "tag" in cmd:
                    return "protocol-v1-frozen\n"
                return "abc123\n"

            fake_proc = mock.Mock(returncode=0, stdout="OK", stderr="")
            out_dir = base / "w8_out"
            config = base / "configs/prod_m2_m3_m4_v1.yaml"
            config.write_bytes((ROOT / "configs/prod_m2_m3_m4_v1.yaml").read_bytes())
            ctx["m1_dir"] = Path(_make_canonical_m1_fixture(base, stable_tail=True)["m1_dir"])
            s412_dir = _make_s412_fixture(base, ctx["m1_dir"], s412_dirty=True)
            lock = build_w7_freeze_manifest.canonical_panel_lock(ctx["m1_dir"])
            lock.update(m1_manifest_sha256=sha256_file(ctx["m1_dir"] / "manifest.json"),
                        runner_config_sha256=sha256_file(config))
            ctx["freeze"].write_text(yaml.safe_dump(lock), encoding="utf-8")
            with (
                mock.patch.object(run_w8_locked.subprocess, "check_output", side_effect=_fake_co),
                mock.patch.object(run_w8_locked.subprocess, "run", return_value=fake_proc) as mock_sub_run,
                mock.patch.object(
                    run_w8_locked,
                    "run_prod_m2_m3_m4",
                    return_value={"experiment_id": "exp1", "scientific_certification": "DESCRIPTIVE_G2_NO_THRESHOLD"},
                ) as mock_run,
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "run_w8_locked.py",
                        "--repo-root", str(base),
                        "--m1-dir", str(ctx["m1_dir"]),
                        "--cert-path", str(ctx["cert_path"]),
                        "--freeze-manifest", str(ctx["freeze"]),
                        "--out-dir", str(out_dir),
                        "--m1-layout", "canonical_s418",
                        "--allow-descriptive-g2",
                        "--s412-dir", str(s412_dir),
                    ],
                ),
            ):
                ctx["freeze"].write_text(yaml.safe_dump({**lock, "query_hash": "0" * 64}), encoding="utf-8")
                with self.assertRaisesRegex(PermissionError, "query_hash differs from W7"):
                    run_w8_locked.main()
                mock_run.assert_not_called()
                self.assertFalse(out_dir.exists())
                ctx["freeze"].write_text(yaml.safe_dump(lock), encoding="utf-8")
                rc = run_w8_locked.main()
            self.assertEqual(rc, 0)
            called_cmd = mock_sub_run.call_args.args[0]
            self.assertIn("-B", called_cmd)
            self.assertTrue(any(str(x).endswith("verify_w7.py") for x in called_cmd))
            self.assertNotIn("--ci", called_cmd)
            self.assertEqual(mock_run.call_args.kwargs["sensitivity_epochs"], (400,))
            self.assertEqual(mock_run.call_args.kwargs["s412_dir"], s412_dir)
            log_row = json.loads((out_dir / "w8_access_log.jsonl").read_text(encoding="utf-8").strip())
            self.assertEqual(log_row["freeze_tag"], "protocol-v1-frozen")
            self.assertEqual(log_row["resolved_config"]["backbone"]["sensitivity_epochs"], [400])
            self.assertEqual(log_row["resolved_config_sha256"], sha256_json(log_row["resolved_config"]))
            self.assertEqual(log_row["query_hash"], lock["query_hash"])
            self.assertEqual(log_row["m1_layout"], "canonical_s418")
            self.assertIs(log_row["allow_descriptive_g2"], True)
            self.assertEqual(log_row["cert_status"], "PASS_WITH_DESCRIPTIVE_G2")
            self.assertIs(log_row["scientific_certified"], False)
            self.assertEqual(log_row["amendment_id"], "AMEND-2026-013")
            self.assertIs(log_row["s412_dirty_state"], True)
            self.assertEqual(log_row["m3_auditor_real_data_limit"], "RETAIN_OR_ABSTAIN_ONLY_NO_REPLACE_DECAY")


class TestBuildW7CanonicalLayout(unittest.TestCase):
    def _make_base(self, base: Path, *, manifest_doc: dict[str, object], stats_doc: dict[str, object] | None = None) -> tuple[dict[str, str], Path, Path]:
        (base / "configs").mkdir(parents=True, exist_ok=True)
        (base / "configs" / "protocol_v1.yaml").write_text(
            yaml.safe_dump({"protocol_version": "v1.0-frozen", "sources": {"proposal_sha256": "p" * 64},
                            "snapshots": {"m4_primary_panel_rule": "eligible_paths(hops=(2,3), cap_per_head=5, salt='prod-m4-v1')"}}),
            encoding="utf-8",
        )
        if stats_doc is not None:
            (base / "configs" / "statistics.yaml").write_text(yaml.safe_dump(stats_doc), encoding="utf-8")
        (base / "data" / "manifests").mkdir(parents=True, exist_ok=True)
        (base / "data" / "manifests" / "sources.lock.json").write_text(
            json.dumps({"proposal_sha256": "p" * 64, "execution_plan_sha256": "e" * 64, "patch_sha256": "t" * 64}),
            encoding="utf-8",
        )
        info = _make_canonical_m1_fixture(base, stable_tail=True)
        (base / "configs/prod_m2_m3_m4_v1.yaml").write_bytes((ROOT / "configs/prod_m2_m3_m4_v1.yaml").read_bytes())
        m24 = base / "m24"
        m24.mkdir(parents=True, exist_ok=True)
        (m24 / "prod_m2_m3_m4_manifest.json").write_text(json.dumps(manifest_doc), encoding="utf-8")
        (m24 / "m4_qa_panel.parquet").write_bytes(b"panel")
        (m24 / "m2_entity_drift.parquet").write_bytes(b"drift")
        return info, m24, base / "out" / "w7.yaml"

    def test_build_w7_reads_canonical_s418_and_wcb_seed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            info, m24, out_yaml = self._make_base(
                base,
                manifest_doc={"seed": 37, "wcb_draws_used": 9999},
                stats_doc={"wcb": {"seed": 37, "draws": 9999}},
            )
            with (
                mock.patch.object(build_w7_freeze_manifest, "ROOT", base),
                mock.patch.object(build_w7_freeze_manifest, "_git_info", return_value=("deadbeef", False)),
                mock.patch.object(
                    sys,
                    "argv",
                    [
                        "build_w7_freeze_manifest.py",
                        "--m1-dir", info["m1_dir"],
                        "--m2-m4-dir", str(m24),
                        "--m1-layout", "canonical_s418",
                        "--out-yaml", str(out_yaml),
                    ],
                ),
            ):
                build_w7_freeze_manifest.main()

            doc = yaml.safe_load(out_yaml.read_text(encoding="utf-8"))
            self.assertEqual(doc["m1_layout"], "canonical_s418")
            self.assertEqual(doc["snapshot_manifest_hash"], info["dataset_sha256"])
            self.assertEqual(doc["data_hash"], info["s417_sha256"])
            self.assertEqual(doc["snapshot_manifest_hash_source"], "manifest.json:bindings.dataset_sha256")
            self.assertEqual(doc["data_hash_source"], "manifest.json:bindings.s417_manifest_sha256")
            self.assertEqual(doc["wcb"], {"seed": 37, "draws": 9999})
            self.assertEqual(doc["query_hash"], sha256_json(["ent_a|rel_1|ent_b|rel_2|ent_c"]))
            self.assertEqual(doc["dry_run"]["panel_parquet_sha256"], sha256_file(m24 / "m4_qa_panel.parquet"))
            self.assertEqual(doc["primary_panel"]["query_transition_count"], 9)
            self.assertEqual(doc["unresolved_config_placeholders"], {})

    def test_build_w7_rejects_missing_or_mismatched_wcb(self) -> None:
        for label, m_doc, s_doc in [
            ("missing_seed", {"wcb_draws_used": 9999}, {"wcb": {"seed": "TO_BE_FROZEN_W7", "draws": 9999}}),
            ("mismatch_seed", {"seed": 101, "wcb_draws_used": 9999}, {"wcb": {"seed": 37, "draws": 9999}}),
            ("mismatch_draws", {"seed": 101, "wcb_draws_used": 199}, {"wcb": {"seed": 101, "draws": 9999}}),
        ]:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as td:
                base = Path(td)
                info, m24, out_yaml = self._make_base(base, manifest_doc=m_doc, stats_doc=s_doc)
                with (
                    mock.patch.object(build_w7_freeze_manifest, "ROOT", base),
                    mock.patch.object(build_w7_freeze_manifest, "_git_info", return_value=("deadbeef", False)),
                    mock.patch.object(
                        sys,
                        "argv",
                        [
                            "build_w7_freeze_manifest.py",
                            "--m1-dir", info["m1_dir"],
                            "--m2-m4-dir", str(m24),
                            "--m1-layout", "canonical_s418",
                            "--out-yaml", str(out_yaml),
                        ],
                    ),
                ):
                    with self.assertRaises(ValueError):
                        build_w7_freeze_manifest.main()


if __name__ == "__main__":
    unittest.main()
