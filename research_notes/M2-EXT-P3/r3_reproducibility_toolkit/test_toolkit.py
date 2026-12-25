"""Comprehensive unit & integration tests for the R2-R3 reproducibility toolkit.

Uses ONLY small synthetic fixtures in TemporaryDirectory (no real checkpoints, no GPU, no WSL).
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

TOOLKIT_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = TOOLKIT_DIR / "fixtures"
for _p in (str(TOOLKIT_DIR), str(FIXTURES_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import generate_fixtures as gf  # noqa: E402
import post_analysis as pa  # noqa: E402
import report_builder as rb  # noqa: E402
import toolkit_common as tc  # noqa: E402
import verify_r2_r3 as vr  # noqa: E402
import visualize as vz  # noqa: E402


def _pins() -> dict[str, object]:
    return {
        "git_commit": tc.EXPECTED_GIT_COMMIT,
        "manifest_sha256": tc.EXPECTED_MANIFEST_SHA256,
        "plan_sha256": tc.EXPECTED_PLAN_SHA256,
        "protocol_sha256": tc.EXPECTED_PROTOCOL_SHA256,
        "roles_sha256": tc.EXPECTED_ROLES_SHA256,
        "run_pin": tc.EXPECTED_RUN_PIN,
        "expected_epochs": gf.FIXTURE_EPOCHS,
        "expected_total_models": tc.EXPECTED_TOTAL_MODELS,
    }


def _resign_receipt(rec_path: Path, ckpt_path: Path) -> None:
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    with np.load(ckpt_path, allow_pickle=False) as z:
        loaded = {k: z[k] for k in z.files}
    rec["checkpoint_sha256"] = tc.sha256_file(ckpt_path)
    rec["checkpoint_size_bytes"] = ckpt_path.stat().st_size
    rec["payload_sha256"] = tc.full_payload_sha256(loaded)
    body = {k: v for k, v in rec.items() if k != "receipt_body_sha256"}
    rec["receipt_body_sha256"] = tc.sha256_json(body)
    rec_path.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    # Update commit_block binding too so the test isolates the numerical/schema failure cleanly
    run_dir = ckpt_path.parent.parent
    cpath = run_dir / f"commit_block_{rec['block_id']}.json"
    cdoc = json.loads(cpath.read_text(encoding="utf-8"))
    cdoc["receipt_sha256"][rec["model_id"]] = rec["receipt_body_sha256"]
    cpath.write_text(json.dumps(cdoc, indent=2) + "\n", encoding="utf-8")


class TestVerifierR2R3(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root_tmp = Path(tempfile.mkdtemp(prefix="p3_tk_suite_"))
        cls.r2 = cls.root_tmp / "r2_base"
        gf.make_fixture_run(cls.r2, created_at_utc="2026-12-24T10:00:00+00:00", workers=1)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.root_tmp, ignore_errors=True)

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="case_", dir=self.root_tmp))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _clone_r2(self, name: str) -> Path:
        dest = self.tmp / name
        shutil.copytree(self.r2, dest)
        return dest

    def test_identical_pass(self) -> None:
        r3 = self._clone_r2("r3_eq")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "PASS")
        self.assertEqual(res["pairwise_summary"]["n_pass"], 168)
        self.assertEqual(res["pairwise_summary"]["n_fail"], 0)
        # Raw RNG state snapshot MUST remain NOT_VERIFIED (schema limitation, never fabricated PASS)
        rng_checks = [c for c in res["checks"] if c["check_id"].endswith(".raw_rng_state_snapshot")]
        self.assertEqual(len(rng_checks), 2)
        self.assertTrue(all(c["status"] == "NOT_VERIFIED" and not c["required"] for c in rng_checks))
        # strict_all_checks=True must surface NOT_VERIFIED instead of PASS
        res_strict = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins(), strict_all_checks=True)
        self.assertEqual(res_strict["overall_status"], "NOT_VERIFIED")

    def test_volatile_metadata_diff_still_pass(self) -> None:
        r3 = self.tmp / "r3_meta"
        gf.make_fixture_run(
            r3,
            created_at_utc="2026-12-25T15:30:00+00:00",
            workers=3,
            seconds_val=9.876,
            max_launch_s=0.456,
        )
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "PASS")
        self.assertEqual(res["pairwise_summary"]["volatile_metadata_diff_models"], 168)
        self.assertEqual(res["pairwise_summary"]["numerical_fail_count"], 0)

    def test_file_order_independent_pairing(self) -> None:
        r3 = self.tmp / "r3_rev"
        gf.make_fixture_run(r3, created_at_utc="2026-12-24T12:00:00+00:00", reverse_write_order=True)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "PASS")
        self.assertEqual(res["pairwise_summary"]["n_pass"], 168)

    def test_one_element_diff(self) -> None:
        r3 = self.tmp / "r3_1elem"
        gf.make_fixture_run(r3, created_at_utc="2026-12-25T00:00:00+00:00", value_offset=1e-12)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        self.assertEqual(res["pairwise_summary"]["n_fail"], 1)
        self.assertEqual(res["pairwise_summary"]["n_pass"], 167)
        bad = [r for r in res["pairwise_models"] if r["status"] == "FAIL"][0]
        self.assertFalse(bad["E_bitwise_equal"])
        self.assertEqual(bad["E_n_diff_bits"], 1)
        self.assertGreater(bad["E_max_abs_diff"], 0.0)

    def test_dtype_mismatch(self) -> None:
        r3 = self._clone_r2("r3_dtype")
        mid = tc.build_expected_specs_minimal(epochs=gf.FIXTURE_EPOCHS)[0]["model_id"]
        cp = r3 / "models" / f"{mid}.npz"
        rp = r3 / "models" / f"{mid}.receipt.json"
        with np.load(cp, allow_pickle=False) as z:
            arrs = {k: z[k] for k in z.files}
        arrs["E"] = arrs["E"].astype(np.float32)
        np.savez(cp, **arrs)
        _resign_receipt(rp, cp)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        bad = [r for r in res["pairwise_models"] if r["model_id"] == mid][0]
        self.assertEqual(bad["status"], "FAIL")
        self.assertIn("E_dtype_mismatch", bad["failure_reasons"])

    def test_shape_mismatch(self) -> None:
        r3 = self._clone_r2("r3_shape")
        mid = tc.build_expected_specs_minimal(epochs=gf.FIXTURE_EPOCHS)[0]["model_id"]
        cp = r3 / "models" / f"{mid}.npz"
        rp = r3 / "models" / f"{mid}.receipt.json"
        with np.load(cp, allow_pickle=False) as z:
            arrs = {k: z[k] for k in z.files}
        arrs["R"] = np.vstack([arrs["R"], arrs["R"][:1]])
        np.savez(cp, **arrs)
        _resign_receipt(rp, cp)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        bad = [r for r in res["pairwise_models"] if r["model_id"] == mid][0]
        self.assertIn("R_shape_mismatch", bad["failure_reasons"])

    def test_missing_receipt(self) -> None:
        r3 = self._clone_r2("r3_norec")
        mid = tc.build_expected_specs_minimal(epochs=gf.FIXTURE_EPOCHS)[0]["model_id"]
        (r3 / "models" / f"{mid}.receipt.json").unlink()
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        r3_inv = [c for c in res["checks"] if c["check_id"] == "R3.models_168"][0]
        self.assertIn(mid, r3_inv["details"]["orphan_npz"])

    def test_bad_hash(self) -> None:
        r3 = self._clone_r2("r3_badhash")
        mid = tc.build_expected_specs_minimal(epochs=gf.FIXTURE_EPOCHS)[0]["model_id"]
        rp = r3 / "models" / f"{mid}.receipt.json"
        rec = json.loads(rp.read_text(encoding="utf-8"))
        rec["checkpoint_sha256"] = "0" * 64
        rp.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        bad = [r for r in res["pairwise_models"] if r["model_id"] == mid][0]
        self.assertIn("checkpoint_sha_mismatch", bad["failure_reasons"])

    def test_duplicate_model_id(self) -> None:
        r3 = self._clone_r2("r3_dupid")
        mid = tc.build_expected_specs_minimal(epochs=gf.FIXTURE_EPOCHS)[0]["model_id"]
        shutil.copy2(r3 / "models" / f"{mid}.npz", r3 / "models" / f"{mid}_dup.npz")
        shutil.copy2(r3 / "models" / f"{mid}.receipt.json", r3 / "models" / f"{mid}_dup.receipt.json")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        r3_inv = [c for c in res["checks"] if c["check_id"] == "R3.models_168"][0]
        self.assertIn(mid, r3_inv["details"]["duplicate_declared_model_ids"])

    def test_missing_model_id(self) -> None:
        r3 = self._clone_r2("r3_miss")
        mid = tc.build_expected_specs_minimal(epochs=gf.FIXTURE_EPOCHS)[0]["model_id"]
        (r3 / "models" / f"{mid}.npz").unlink()
        (r3 / "models" / f"{mid}.receipt.json").unlink()
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertNotEqual(res["overall_status"], "PASS")
        self.assertEqual(res["overall_status"], "INCOMPLETE")
        bad = [r for r in res["pairwise_models"] if r["model_id"] == mid][0]
        self.assertEqual(bad["status"], "INCOMPLETE")

    def test_resume_metrics_segmented_properly(self) -> None:
        r3 = self.tmp / "r3_resume"
        gf.make_fixture_run(r3, include_interrupted_attempt=True)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "PASS")
        m_chk = [c for c in res["checks"] if c["check_id"] == "R3.metrics_jsonl"][0]
        self.assertEqual(m_chk["status"], "PASS")
        self.assertEqual(m_chk["details"]["completed_attempts_count"], 24)
        self.assertEqual(m_chk["details"]["interrupted_attempts_count"], 1)
        self.assertGreater(m_chk["details"]["total_lines"], m_chk["details"]["completed_rows_count"])

    def test_incomplete_r3_blocks(self) -> None:
        r3 = self.tmp / "r3_partial"
        gf.make_fixture_run(r3, max_blocks_complete=2)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "INCOMPLETE")
        self.assertEqual(res["pairwise_summary"]["n_pass"], 84)
        self.assertEqual(res["pairwise_summary"]["n_incomplete"], 84)

    def test_missing_r3_directory(self) -> None:
        res = vr.compare_r2_r3(self.r2, self.tmp / "nonexistent_r3", expected_pins=_pins(), allow_missing_r3=True)
        self.assertEqual(res["overall_status"], "INCOMPLETE")
        self.assertEqual(res["r2_status"], "PASS")
        self.assertEqual(res["r3_status"], "INCOMPLETE")

    def test_missing_required_field(self) -> None:
        r3 = self._clone_r2("r3_noreq")
        reg_path = r3 / "registration.json"
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        del reg["plan_sha256"]
        reg_path.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "NOT_VERIFIED")
        reg_chk = [c for c in res["checks"] if c["check_id"] == "R3.registration"][0]
        self.assertEqual(reg_chk["status"], "NOT_VERIFIED")

    def test_manifest_mismatch(self) -> None:
        r3 = self._clone_r2("r3_manifest")
        reg_path = r3 / "registration.json"
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        reg["manifest_sha256"] = "f" * 64
        reg_path.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")

    def test_nan_inf_detected(self) -> None:
        r3 = self._clone_r2("r3_nan")
        mid = tc.build_expected_specs_minimal(epochs=gf.FIXTURE_EPOCHS)[0]["model_id"]
        cp = r3 / "models" / f"{mid}.npz"
        rp = r3 / "models" / f"{mid}.receipt.json"
        with np.load(cp, allow_pickle=False) as z:
            arrs = {k: z[k] for k in z.files}
        arrs["E"][0, 0] = np.nan
        np.savez(cp, **arrs)
        _resign_receipt(rp, cp)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        bad = [r for r in res["pairwise_models"] if r["model_id"] == mid][0]
        self.assertIn("E_nonfinite", bad["failure_reasons"])

    def test_truncated_metrics_incomplete_fail(self) -> None:
        r3 = self._clone_r2("r3_trunc")
        mp = r3 / "metrics.jsonl"
        raw = mp.read_bytes()
        mp.write_bytes(raw[:-5])  # drop final bytes + newline
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        m_chk = [c for c in res["checks"] if c["check_id"] == "R3.metrics_jsonl"][0]
        self.assertTrue(m_chk["details"]["truncated_final_newline"])

    def test_wn18rr_1170_rejected(self) -> None:
        r3 = self._clone_r2("r3_1170")
        (r3 / "models" / "WN18RR_1170__b0__p0__P3-Base.npz").write_bytes(b"bad")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        r3_inv = [c for c in res["checks"] if c["check_id"] == "R3.models_168"][0]
        self.assertTrue(len(r3_inv["details"]["wn1170_found"]) == 1)

    def test_extra_orphan_file(self) -> None:
        r3 = self._clone_r2("r3_extra")
        (r3 / "models" / "UNEXPECTED__b0__p0__P3-Base.npz").write_bytes(b"extra")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        r3_inv = [c for c in res["checks"] if c["check_id"] == "R3.models_168"][0]
        self.assertIn("UNEXPECTED__b0__p0__P3-Base", r3_inv["details"]["extra_npz"])

    def test_native_parity_fail(self) -> None:
        r3 = self._clone_r2("r3_badnat")
        np_path = r3 / "native.json"
        nat = json.loads(np_path.read_text(encoding="utf-8"))
        nat["max_abs_diff"][0]["E"] = 1e-15
        np_path.write_text(json.dumps(nat, indent=2) + "\n", encoding="utf-8")
        reg_path = r3 / "registration.json"
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        reg["native_sha256"] = tc.sha256_file(np_path)
        reg_path.write_text(json.dumps(reg, indent=2) + "\n", encoding="utf-8")
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        self.assertEqual(res["overall_status"], "FAIL")
        nat_chk = [c for c in res["checks"] if c["check_id"] == "R3.native_parity"][0]
        self.assertEqual(nat_chk["status"], "FAIL")
        self.assertIn("seed_idx_0_nonzero_diff", nat_chk["details"]["issues"])

    def test_post_analysis_factor_isolation_and_non_pooling(self) -> None:
        # Verify degenerate Procrustes raises fail-closed error
        rng = np.random.default_rng(3)
        a = np.zeros((10, 8), dtype=np.float64)
        a[:, 0] = rng.normal(size=10)
        with self.assertRaises(RuntimeError):
            pa.fit_centered_procrustes(a, a, strict_geometry=True)
        # Verify non-pooling helper matches contract
        stub = {
            "h1_summary": {
                "WN18RR": {
                    "v1_full_fit": {"mean_edge_minus_control": -0.036135},
                    "v2_5fold_mean": {"mean_edge_minus_control": -0.036148},
                },
                "FACT": {
                    "v1_full_fit": {"mean_edge_minus_control": -0.000839},
                    "v2_5fold_mean": {"mean_edge_minus_control": -0.000796},
                },
            }
        }
        diff = pa.compare_scientific_summaries(stub, stub)
        self.assertFalse(diff["pooling_performed"])
        self.assertEqual(diff["n_independent_blocks_max"], 4)

    def test_safety_guards_and_no_overwrite(self) -> None:
        with self.assertRaises(ValueError):
            tc.check_safe_output_dir(Path("runs/p3_full168_r2"))
        with self.assertRaises(ValueError):
            tc.check_safe_output_dir(Path("C:/Users/ducan/evolving-kg-drift-runs/p3_full168_r3"))
        with self.assertRaises(ValueError):
            tc.check_safe_output_dir(Path("data/locked_test/out"))
        existing = self.tmp / "already_exists"
        existing.mkdir()
        (existing / "keep.txt").write_text("do not delete", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            tc.check_safe_output_dir(existing)
        # Dry-run writes nothing
        dry_out = self.tmp / "dry_target"
        rc = vr.main(["--mode", "compare", "--r2-dir", str(self.r2), "--r3-dir", str(self.tmp / "absent"), "--out-dir", str(dry_out), "--dry-run"])
        self.assertEqual(rc, 0)
        self.assertFalse(dry_out.exists())

    def test_post_analysis_procrustes_v1_v2_and_stats(self) -> None:
        rng = np.random.default_rng(7)
        a = rng.normal(size=(40, 8))
        q, _ = np.linalg.qr(rng.normal(size=(8, 8)))
        b = a @ q
        fit = np.arange(25)
        ev = np.arange(25, 40)
        folds = np.arange(25) % 5
        d1, d2, qs, diags = pa.compute_deltas_v1_and_v2(a, b, fit, ev, folds)
        self.assertEqual(len(qs), 5)
        self.assertLess(float(np.max(d1)), 1e-12)
        self.assertLess(float(np.max(d2)), 1e-12)
        self.assertGreaterEqual(diags["v1"]["rank_fraction"], 0.99)
        t = pa.exact_block_tests([1.0, 2.0, 3.0, 4.0])
        self.assertEqual(t["exact_sign_flip_p_two_sided"], 0.125)
        self.assertEqual(t["exact_wilcoxon_signed_rank_p_two_sided"], 0.125)
        self.assertEqual(t["resolution_min_p"], 0.125)

    def test_post_analysis_kitagawa_and_delta_r(self) -> None:
        kd = pa.kitagawa_decomposition(
            {"d=u": np.array([1.0, 2.0]), "d>u": np.array([5.0, 6.0, 7.0])},
            {"d=u": np.array([2.0, 3.0, 4.0]), "d>u": np.array([4.0])},
        )
        assert kd is not None
        self.assertAlmostEqual(kd["low_minus_high"], kd["within"] + kd["composition"], places=12)
        rng = np.random.default_rng(99)
        ra = rng.normal(size=(5, 8))
        q, _ = np.linalg.qr(rng.normal(size=(8, 8)))
        # Scale rb by 2x along same rotated direction: L2 > 0 while (1 - cosine) == 0!
        rb = 2.0 * (ra @ q.T)
        rs = pa.compute_relation_shifts(ra, rb, [q])
        self.assertGreater(float(rs["l2"].mean()), 0.5)
        self.assertLess(float(rs["one_minus_cos"].max()), 1e-12)
        self.assertGreater(float(rs["norm_diff_b_minus_a"].mean()), 0.5)

    def test_post_analysis_non_pooling_comparison(self) -> None:
        stub = {
            "h1_summary": {
                "WN18RR": {
                    "v1_full_fit": {"mean_edge_minus_control": -0.036},
                    "v2_5fold_mean": {"mean_edge_minus_control": -0.0361},
                },
                "FACT": {
                    "v1_full_fit": {"mean_edge_minus_control": -0.0008},
                    "v2_5fold_mean": {"mean_edge_minus_control": -0.00079},
                },
            }
        }
        diff = pa.compare_scientific_summaries(stub, stub)
        self.assertFalse(diff["pooling_performed"])
        self.assertEqual(diff["n_independent_blocks_max"], 4)
        self.assertTrue(diff["h1_edge_minus_control_diff"]["WN18RR"]["v1_full_fit"]["exact_equal"])

    def test_pending_visualize_and_report(self) -> None:
        fig_dir = self.tmp / "figs_pending"
        files = vz.generate_all_figures(fig_dir)
        self.assertEqual(len(files), 6)
        for fn in files:
            self.assertTrue((fig_dir / fn).is_file())
            self.assertGreater((fig_dir / fn).stat().st_size, 1000)
        manifest = json.loads((fig_dir / "figures_manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["pending_placeholders"])

        rep_out = self.tmp / "REPORT_PENDING.md"
        text = rb.render_report(TOOLKIT_DIR / "R3_REPRODUCIBILITY_REPORT_TEMPLATE.md", rep_out)
        self.assertIn("PENDING", text)
        self.assertNotIn("{{", text)
        with self.assertRaises(FileExistsError):
            rb.render_report(TOOLKIT_DIR / "R3_REPRODUCIBILITY_REPORT_TEMPLATE.md", rep_out)

    def test_verify_outputs_json_and_csv(self) -> None:
        r3 = self.tmp / "r3_out"
        gf.make_fixture_run(r3, include_interrupted_attempt=True, value_offset=1e-9)
        res = vr.compare_r2_r3(self.r2, r3, expected_pins=_pins())
        out_dir = self.tmp / "verify_out"
        vr.write_outputs(out_dir, res)
        self.assertTrue((out_dir / "verification_report.json").is_file())
        self.assertTrue((out_dir / "verification_checks.csv").is_file())
        self.assertTrue((out_dir / "pairwise_model_diff.csv").is_file())
        self.assertTrue((out_dir / "failed_or_unverified_models.csv").is_file())
        with self.assertRaises(FileExistsError):
            vr.write_outputs(out_dir, res)


if __name__ == "__main__":
    unittest.main(verbosity=2)
