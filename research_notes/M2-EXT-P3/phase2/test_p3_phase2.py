"""Pure-stdlib unittest suite for M2-EXT-P3 Phase 2 (p3_phase2_v1).

ZERO pytest or torch dependency at import time.
NO GPU, NO pilot, NO training on real KGs.
Explicitly does NOT claim GPU bit parity from CPU execution.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]


class _ProbeFactory:
    def __init__(self, processes: list[Any], stderr_text: bytes) -> None:
        self.processes = processes
        self.stderr_text = stderr_text

    def __call__(self, stderr: Any) -> Any:
        stderr.write(self.stderr_text)
        return self.processes.pop(0)


for _sub in (
    "research_notes/M2-EXT-20261221",
    "research_notes/M2-GPU12-20261220",
    "research_notes/M2-B5-20261213/measurement",
    "src",
):
    _p = str(REPO_ROOT / _sub)
    if _p not in sys.path:
        sys.path.append(_p)
if sys.path[0] != str(HERE):
    sys.path.insert(0, str(HERE))

import engine  # noqa: E402
import engine_p3  # noqa: E402
import graphs_p3  # noqa: E402
import runner_p3  # noqa: E402

assert Path(graphs_p3.__file__).resolve() == (HERE / "graphs_p3.py").resolve()
assert Path(engine_p3.__file__).resolve() == (HERE / "engine_p3.py").resolve()
assert Path(runner_p3.__file__).resolve() == (HERE / "runner_p3.py").resolve()
assert (
    Path(engine.__file__).resolve()
    == (REPO_ROOT / "research_notes/M2-EXT-20261221/engine.py").resolve()
)

_HAS_TORCH = importlib.util.find_spec("torch") is not None
EXPECTED_SPECS_168_SHA256 = (
    "1ae5f4bf9910c958657a8333edd34e6e5c6093e6e0ad0a7df8e032ed56d60e2d"
)


def _fixture_graph() -> dict[str, Any]:
    triples = sorted(
        [
            ("e0", "r0", "e0"),  # self-loop
            ("e0", "r0", "e1"),  # reciprocal pair with e1->e0
            ("e1", "r0", "e0"),
            ("e1", "r1", "e2"),
            ("e2", "r1", "e3"),
            ("e3", "r2", "e4"),
            ("e4", "r2", "e5"),
            ("e5", "r0", "e6"),
            ("e6", "r1", "e7"),
            ("e7", "r2", "e0"),
            ("e2", "r0", "e5"),
            ("e4", "r1", "e1"),
        ]
    )
    entities = sorted({x for h, _, t in triples for x in (h, t)})
    relations = {r: i for i, r in enumerate(sorted({r for _, r, _ in triples}))}
    return {"entities": entities, "relations": relations, "triples": triples}


class TestP3ParityAndIsolation(unittest.TestCase):
    def test_slot_indexed_bit_exact_vs_legacy_engine_three_seeds(self) -> None:
        g = _fixture_graph()
        epochs = 5
        for seed in (13, 37, 101):
            dom = f"p3-parity-fixture|s{seed}"
            ej = engine.job(g, seed, dom)
            pj = engine_p3.job(
                g,
                init_seed=seed,
                neg_seed=seed,
                batch_seed=seed,
                domain=dom,
                neg_mode="slot_indexed",
            )
            e_leg, r_leg = engine.init(ej)
            e_p3, r_p3 = engine_p3.init(pj)
            self.assertEqual(e_leg.tobytes(), e_p3.tobytes(), f"E init mismatch seed={seed}")
            self.assertEqual(r_leg.tobytes(), r_p3.tobytes(), f"R init mismatch seed={seed}")

            slots_leg = np.stack(list(engine.schedule(ej, epochs)), axis=0)
            slots_p3 = np.stack(list(engine_p3.schedule(pj, epochs)), axis=0)
            self.assertEqual(slots_leg.tobytes(), slots_p3.tobytes(), f"slots mismatch seed={seed}")

            ef_leg, rf_leg, lf_leg = engine_p3.run_slots_cpu(e_leg, r_leg, slots_leg)
            ef_p3, rf_p3, lf_p3 = engine_p3.run_slots_cpu(e_p3, r_p3, slots_p3)
            self.assertEqual(ef_leg.tobytes(), ef_p3.tobytes(), f"final E mismatch seed={seed}")
            self.assertEqual(rf_leg.tobytes(), rf_p3.tobytes(), f"final R mismatch seed={seed}")
            self.assertEqual(lf_leg.tobytes(), lf_p3.tobytes(), f"loss mismatch seed={seed}")
            self.assertEqual(float(np.max(np.abs(ef_p3 - ef_leg))), 0.0)
            self.assertEqual(float(np.max(np.abs(rf_p3 - rf_leg))), 0.0)
            self.assertEqual(float(np.max(np.abs(lf_p3 - lf_leg))), 0.0)

            # CPU trainer must never claim GPU parity or hardcode parity_verified=True
            _, _, _, info = engine_p3.train_cpu([pj], epochs, allow_slot_indexed=True)
            self.assertEqual(info["execution_backend"], "cpu_fixture_only")
            self.assertFalse(info["gpu_parity_claimed"])
            self.assertFalse(info["parity_verified"])

    @unittest.skipUnless(
        _HAS_TORCH,
        "torch not installed; optional TransEModel/PyTorch <1e-13 tolerance check skipped",
    )
    def test_optional_transe_model_float_tolerance(self) -> None:
        import run_a1_screening as a

        from kge.model import TransEConfig, TransEModel

        g = _fixture_graph()
        epochs = 5
        entities = g["entities"]
        rel_names = sorted(g["relations"])
        e2i = {e: i for i, e in enumerate(entities)}
        r2i = {r: i for i, r in enumerate(rel_names)}
        rows = list(range(len(entities)))
        triples = [(e2i[h], r2i[r], e2i[t]) for h, r, t in g["triples"]]
        pos = set(triples)

        for seed in (13, 37, 101):
            dom = f"p3-parity-fixture|s{seed}"
            pj = engine_p3.job(
                g,
                init_seed=seed,
                neg_seed=seed,
                batch_seed=seed,
                domain=dom,
                neg_mode="slot_indexed",
            )
            e0, r0 = engine_p3.init(pj)
            slots = np.stack(list(engine_p3.schedule(pj, epochs)), axis=0)
            ef_p3, rf_p3, lf_p3 = engine_p3.run_slots_cpu(e0, r0, slots)

            cfg = TransEConfig(
                dimension=64,
                norm=2,
                margin=2.0,
                seed=seed,
                epochs=epochs,
                learning_rate=0.01,
                batch_size=1,
                normalize_entities=True,
            )
            model = TransEModel(e2i, r2i, cfg)
            model.entity_embeddings = [a._id_vector(seed, dom, "entity", e) for e in entities]
            model.relation_embeddings = [a._id_vector(seed, dom, "relation", r) for r in rel_names]
            rng = a.SplitStream(seed, dom, rows)
            losses = np.array([model.train_epoch(triples, rng, pos) for _ in range(epochs)], dtype=np.float64)
            em = np.asarray(model.entity_embeddings, dtype=np.float64)
            rm = np.asarray(model.relation_embeddings, dtype=np.float64)
            # Float tolerance (<1e-13), NOT claimed bit-exact
            self.assertLess(float(np.max(np.abs(ef_p3 - em))), 1e-13)
            self.assertLess(float(np.max(np.abs(rf_p3 - rm))), 1e-13)
            self.assertLess(float(np.max(np.abs(lf_p3 - losses))), 1e-13)

    def test_edge_keyed_factor_isolation(self) -> None:
        g = _fixture_graph()
        dom = "p3-iso-fixture|b0|p0|G0"
        epochs = 4
        j_base = engine_p3.job(g, init_seed=13, neg_seed=13, batch_seed=13, domain=dom)
        j_init = engine_p3.job(g, init_seed=37, neg_seed=13, batch_seed=13, domain=dom)
        j_neg = engine_p3.job(g, init_seed=13, neg_seed=37, batch_seed=13, domain=dom)
        j_batch = engine_p3.job(g, init_seed=13, neg_seed=13, batch_seed=37, domain=dom)
        j_full = engine_p3.job(g, init_seed=37, neg_seed=37, batch_seed=37, domain=dom)

        e_base, r_base = engine_p3.init(j_base)
        e_init, r_init = engine_p3.init(j_init)
        e_neg, r_neg = engine_p3.init(j_neg)
        e_batch, r_batch = engine_p3.init(j_batch)
        e_full, r_full = engine_p3.init(j_full)

        s_base = np.stack(list(engine_p3.schedule(j_base, epochs)), axis=0)
        s_init = np.stack(list(engine_p3.schedule(j_init, epochs)), axis=0)
        s_neg = np.stack(list(engine_p3.schedule(j_neg, epochs)), axis=0)
        s_batch = np.stack(list(engine_p3.schedule(j_batch, epochs)), axis=0)
        s_full = np.stack(list(engine_p3.schedule(j_full, epochs)), axis=0)

        self.assertEqual(s_base.tobytes(), s_init.tobytes())
        self.assertNotEqual(e_base.tobytes(), e_init.tobytes())
        self.assertNotEqual(r_base.tobytes(), r_init.tobytes())

        self.assertEqual(e_base.tobytes(), e_neg.tobytes())
        self.assertEqual(r_base.tobytes(), r_neg.tobytes())
        self.assertEqual(s_base[:, :, :3].tobytes(), s_neg[:, :, :3].tobytes())
        self.assertNotEqual(s_base[:, :, 3:].tobytes(), s_neg[:, :, 3:].tobytes())

        self.assertEqual(e_base.tobytes(), e_batch.tobytes())
        self.assertEqual(r_base.tobytes(), r_batch.tobytes())
        self.assertNotEqual(s_base[:, :, :3].tobytes(), s_batch[:, :, :3].tobytes())
        for ep in range(epochs):
            map_base = {(int(x[0]), int(x[1]), int(x[2])): (int(x[3]), int(x[4])) for x in s_base[ep]}
            map_batch = {(int(x[0]), int(x[1]), int(x[2])): (int(x[3]), int(x[4])) for x in s_batch[ep]}
            self.assertEqual(map_base, map_batch)

        self.assertEqual(e_init.tobytes(), e_full.tobytes())
        self.assertEqual(r_init.tobytes(), r_full.tobytes())
        self.assertEqual(s_batch[:, :, :3].tobytes(), s_full[:, :, :3].tobytes())
        for ep in range(epochs):
            map_neg = {(int(x[0]), int(x[1]), int(x[2])): (int(x[3]), int(x[4])) for x in s_neg[ep]}
            map_full = {(int(x[0]), int(x[1]), int(x[2])): (int(x[3]), int(x[4])) for x in s_full[ep]}
            self.assertEqual(map_neg, map_full)


class TestP3GuardsAndContract(unittest.TestCase):
    def test_torch_pilot_scope_before_cuda_import(self) -> None:
        import torch_p3

        job = engine_p3.job(
            _fixture_graph(), init_seed=13, neg_seed=13, batch_seed=13,
            domain="p3-parity-fixture|s13", neg_mode="slot_indexed",
        )
        self.assertEqual(torch_p3._validate(job, 20, True), (8, 3, 12))
        for epochs in (False, True, 1.0, 0, 21, 400):
            with self.assertRaises(ValueError):
                torch_p3._validate(job, epochs, True)
        with self.assertRaisesRegex(ValueError, "Graph or mapping"):
            torch_p3._validate(replace(job, edges=job.edges[::-1]), 20, True)
        edge = replace(job, neg_mode="edge_keyed", domain="p3-v1|WN18RR|b0|p0|G0")
        with self.assertRaisesRegex(ValueError, "Graph or mapping"):
            torch_p3._validate(edge, 20, False)
        with self.assertRaisesRegex(ValueError, "Outside bounded"):
            torch_p3._validate(replace(edge, domain="p3-v1|WN18RR|b1|p0|G0"), 20, False)

    def test_torch_runtime_and_scalar_guards(self) -> None:
        import torch_p3
        import torch_pilot

        cuda = Mock()
        cuda.is_available.return_value = True
        cuda.get_device_capability.return_value = (8, 6)
        stub = SimpleNamespace(__version__="2.9.1+cu128", version=SimpleNamespace(cuda="12.8"), cuda=cuda)
        with patch.object(sys, "version_info", (3, 11)), self.assertRaisesRegex(RuntimeError, "Python 3.12"):
            torch_p3._check_runtime(stub)
        with patch.object(sys, "version_info", (3, 12)):
            torch_p3._check_runtime(stub)
            cuda.get_device_capability.return_value = (8, 9)
            with self.assertRaisesRegex(RuntimeError, "capability"):
                torch_p3._check_runtime(stub)
        for bad in (True, False, "0.01", None, float("nan"), float("inf"), 0, -1, 1.5):
            self.assertFalse(runner_p3.valid_launch(bad))
        self.assertTrue(runner_p3.valid_launch(0.01))
        self.assertEqual(torch_p3._launch_scalars(8, 3, 12, 0, 12), [8, 3, 1, 12, 0, 12])
        for bad in (True, 0.0, -1, 2**31):
            with self.assertRaisesRegex(ValueError, "int32"):
                torch_p3._launch_scalars(8, 3, 12, bad, 12)
        with self.assertRaisesRegex(ValueError, "Only parity"):
            torch_pilot.execute(SimpleNamespace(mode="full"))
        for bad in (True, 20.0, -1):
            with self.assertRaisesRegex(ValueError, "epochs"):
                runner_p3.build_plan_168(epochs=bad)
        self.assertEqual(len(torch_pilot.pilot_specs()), 14)
        torch_pilot.code_hashes()
        result = (np.zeros((8, 64)), np.zeros((3, 64)), np.zeros(20))
        self.assertEqual(torch_pilot.compare(result, result)["final_loss"], 0.0)
        with self.assertRaisesRegex(ValueError, "Bit mismatch"):
            torch_pilot.compare(result, (result[0], result[1], -result[2]))

    def test_torch_harness_without_native_is_blocked(self) -> None:
        import torch_pilot

        # CPU-only plumbing test. No real reference import is attempted.
        def cpu_fixture(jobs: list[engine_p3.Job], epochs: int, *, fixture: bool):
            e, r, loss, info = engine_p3.train_cpu(jobs, epochs, allow_slot_indexed=fixture)
            info["max_launch_s"] = 0.001
            return e, r, loss, info

        pilot = Mock()
        pilot.train_batch.side_effect = cpu_fixture
        with tempfile.TemporaryDirectory() as td, patch.object(engine, "gpu") as native:
            out = Path(td)
            self.assertFalse(torch_pilot.parity(out, pilot, native=False))
            native.assert_not_called()
            self.assertEqual(len(list(out.glob("torch_fixture_*.json"))), 3)
            self.assertEqual(json.loads((out / "native.json").read_text())["status"], "BLOCKED")
            with self.assertRaises(FileExistsError):
                torch_pilot.save(out, "native", status="PASS")
        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(engine, "gpu", side_effect=ImportError("WDAC")),
            patch.object(torch_pilot.backend, "_resources", return_value={}),
        ):
            self.assertFalse(torch_pilot.parity(Path(td), pilot, native=True))
            self.assertIn("WDAC", (Path(td) / "native.json").read_text())

    def test_persistent_probe_rejects_stale_malformed_and_timeout(self) -> None:
        import pilot_resources as monitor

        raw = b'{"id":"2","total":16900000000,"free":4000000000}\n'
        self.assertEqual(monitor.parse(raw, 2), (16_900_000_000, 4_000_000_000))
        for bad in (raw + raw, raw[:-1], raw.replace(b"4000000000", b"true"), raw.replace(b'"2"', b'"1"')):
            with self.assertRaises(RuntimeError):
                monitor.parse(bad, 2)
        self.assertIn("Microsoft.VisualBasic.Devices.ComputerInfo", monitor.COMMAND)
        self.assertIn("AvailablePhysicalMemory", monitor.COMMAND)
        self.assertNotIn("Get-CimInstance", monitor.COMMAND)
        proc = Mock()
        proc.poll.return_value = None
        proc.stdin = Mock()
        proc.stdout = Mock()
        proc.stdout.fileno.return_value = 1
        probe = monitor.HostProbe(lambda _stderr: proc)
        try:
            with patch.object(monitor.select, "select", return_value=([], [], [])), self.assertRaises(TimeoutError):
                probe.sample()
        finally:
            probe.close()

    def test_host_probe_respawns_once_with_diagnostics(self) -> None:
        import pilot_resources as monitor

        payload = b'{"id":"1","total":16900000000,"free":4000000000}\n'
        for failure in ("poll", "eof", "broken_pipe"):
            with self.subTest(failure=failure):
                old, new = Mock(), Mock()
                old.stdin, old.stdout = Mock(), Mock()
                old.stdout.fileno.return_value = 10
                new.stdin, new.stdout = Mock(), Mock()
                new.stdout.fileno.return_value = 11
                old.poll.return_value = 7 if failure == "poll" else None
                old.wait.return_value = 7 if failure == "poll" else -1
                new.poll.return_value = None
                if failure == "broken_pipe":
                    old.stdin.write.side_effect = BrokenPipeError("closed")
                if failure == "eof":
                    old.stdin.write.return_value = None
                spawn = _ProbeFactory([old, new], b"probe died")
                probe = monitor.HostProbe(spawn)
                reads = ([b"", payload] if failure == "eof" else [payload])
                with patch.object(monitor.select, "select", return_value=([new.stdout], [], [])), \
                     patch.object(monitor.os, "read", side_effect=reads):
                    self.assertEqual(probe.sample(), (16_900_000_000, 4_000_000_000))
                self.assertEqual(probe.respawns, 1)
                self.assertEqual(probe.respawn_events[0]["returncode"], 7 if failure == "poll" else -1)
                self.assertIn("probe died", probe.respawn_events[0]["stderr_tail"])
                probe.close()

    def test_host_probe_second_exit_fails_closed_without_second_respawn(self) -> None:
        import pilot_resources as monitor

        old, new = Mock(), Mock()
        old.stdin, old.stdout = Mock(), Mock()
        new.stdin, new.stdout = Mock(), Mock()
        old.poll.return_value = 3
        old.wait.return_value = 3
        new.poll.return_value = 9
        new.wait.return_value = 9
        spawn = _ProbeFactory([old, new], b"root cause")
        probe = monitor.HostProbe(spawn)
        with self.assertRaisesRegex(RuntimeError, "1 respawn.*returncode=9.*root cause"):
            probe.sample()
        self.assertEqual(probe.respawns, 1)
        probe.close()

    def test_host_probe_bad_reply_does_not_respawn(self) -> None:
        import pilot_resources as monitor

        proc = Mock()
        proc.stdin, proc.stdout = Mock(), Mock()
        proc.stdout.fileno.return_value = 12
        proc.poll.return_value = None
        probe = monitor.HostProbe(_ProbeFactory([proc], b""))
        try:
            with patch.object(monitor.select, "select", return_value=([proc.stdout], [], [])), \
                 patch.object(monitor.os, "read", return_value=b"not-json\n"), \
                 self.assertRaises((RuntimeError, ValueError)):
                probe.sample()
            self.assertEqual(probe.respawns, 0)
        finally:
            probe.close()

    def test_persistent_probe_cleanup_tolerates_closed_pipe(self) -> None:
        import pilot_resources as monitor

        proc = Mock()
        proc.__enter__ = Mock(return_value=proc)
        proc.__exit__ = Mock(return_value=False)
        proc.stdin = Mock()
        proc.stdin.close.side_effect = BrokenPipeError("already closed")
        with patch.object(runner_p3, "_wsl2", return_value=True), patch.object(
            monitor.subprocess, "Popen", return_value=proc
        ), monitor.host_probe(runner_p3):
            self.assertIsNotNone(runner_p3.HOST_PROBE)
        self.assertIsNone(runner_p3.HOST_PROBE)

    def test_wsl_host_ram_fallback_uses_bytes_without_wmi(self) -> None:
        import runner_p3

        payload = b'{"total":16900000000,"free":4000000000}'
        with patch.object(runner_p3, "HOST_PROBE", None), \
             patch.object(runner_p3, "_wsl2", return_value=True), \
             patch.object(runner_p3.subprocess, "check_output", return_value=payload) as check:
            self.assertEqual(runner_p3._windows_host_ram(), (16_900_000_000, 4_000_000_000))
        command = check.call_args.args[0][-1]
        self.assertIn("Microsoft.VisualBasic.Devices.ComputerInfo", command)
        self.assertNotIn("Get-CimInstance", command)

    def test_parallel_edge_stream_matches_serial(self) -> None:
        import pilot_stream

        jobs = [engine_p3.job(_fixture_graph(), init_seed=13, neg_seed=37, batch_seed=101,
                              domain=f"batch-{i}") for i in range(7)]
        self.assertEqual(pilot_stream.worker_count(7, 5.0), 3)
        self.assertEqual(pilot_stream.worker_count(7, 2.1), 1)
        self.assertEqual(pilot_stream.worker_count(7, 10.0, 5), 5)
        self.assertEqual(pilot_stream.worker_count(2, 10.0, 6), 2)
        for invalid in (0, 7, True, 2.0):
            with self.assertRaises(ValueError):
                pilot_stream.worker_count(7, 10.0, invalid)
        for invalid in (True, 2.0):
            with self.assertRaises(ValueError):
                pilot_stream.worker_count(invalid, 10.0)
        with self.assertRaises(ValueError):
            pilot_stream.worker_count(7, 1.99)
        gate = Mock()
        with pilot_stream.stream(jobs, 3, 3, gate) as (initial, stream, times):
            rows = list(stream)
            self.assertEqual(len(times), 12)
            for i, job in enumerate(jobs):
                for a, b in zip(initial[i], engine_p3.init(job), strict=True):
                    self.assertEqual(a.tobytes(), b.tobytes())
                for slots, reference in zip(rows, engine_p3.schedule(job, 3), strict=True):
                    self.assertEqual(slots[i].tobytes(), reference.tobytes())
        self.assertGreaterEqual(gate.call_count, 4)
        with self.assertRaises(ValueError), pilot_stream.stream(jobs, 20, 7, gate):
            self.fail("invalid worker count")
        with self.assertRaises(RuntimeError), pilot_stream.stream(
            jobs, 20, 2, Mock(side_effect=RuntimeError("low RAM"))
        ):
            self.fail("resource failure")

    def test_full_plan_partition_receipt_gates_and_old_pilot_receipts(self) -> None:
        import torch_pilot

        full = torch_pilot.full_specs()
        self.assertEqual(len(full), 168)
        self.assertEqual(len({s.model_id for s in full}), 168)
        self.assertEqual(sorted({s.block_id for s in full}), [0, 1, 2, 3])
        self.assertEqual([sum(s.block_id == b for s in full) for b in range(4)], [42] * 4)
        self.assertNotIn("WN18RR_1170", {s.dataset_variant for s in full})
        first = full[0]
        job = engine_p3.job(
            torch_pilot.graph_lookup()[first.graph_variant], init_seed=first.init_seed,
            neg_seed=first.neg_seed, batch_seed=first.batch_seed,
            domain=first.domain, neg_mode=first.neg_mode,
        )
        import torch_p3

        self.assertEqual(torch_p3._validate(job, 400, False, mode="full"),
                         (len(job.ids), len(job.labels), len(job.edges)))
        with self.assertRaisesRegex(ValueError, "pilot/full"):
            torch_p3._validate(job, 400, False, mode="pilot")
        for epochs in (0, -1, 401, True):
            with self.assertRaises(ValueError):
                runner_p3.build_plan_168(epochs=epochs)

        receipt = {
            "execution_backend": "torch_cuda", "max_launch_s": 0.01,
            "kernel_max_seconds": 0.01, "spec": {"epochs": 400},
            "specs_sha256": torch_pilot.FULL_PLAN_SHA,
            "manifest_sha256": runner_p3.EXPECTED_R3_MANIFEST_SHA,
            "parity_verified": True, "gpu_parity_claimed": True,
        }
        self.assertIsNone(runner_p3._gpu_receipt_error(receipt, 400))
        for bad_receipt, epochs in (
            ({**receipt, "spec": {"epochs": 401}}, 401),
            ({**receipt, "spec": {"epochs": 21}}, 21),
            ({**receipt, "specs_sha256": "0" * 64}, 400),
            ({**receipt, "manifest_sha256": "0" * 64}, 400),
            ({**receipt, "parity_verified": False}, 400),
            ({**receipt, "gpu_parity_claimed": False}, 400),
        ):
            self.assertIsNotNone(runner_p3._gpu_receipt_error(bad_receipt, epochs))

        old = REPO_ROOT / "outputs/m2_ext_p3/pilot_e744_r3"
        registration = json.loads((old / "registration.json").read_text(encoding="utf-8"))
        old_specs = torch_pilot.pilot_specs()
        self.assertEqual(len(old_specs), 14)
        for spec in old_specs:
            _, receipt_path = runner_p3.model_paths(old / "models", spec.model_id)
            legacy_receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(
                runner_p3.verify_model_receipt(
                    old / "models", spec, registration["run_pin"],
                    expected_backend="torch_cuda",
                    expected_manifest_sha256=registration["manifest"],
                    expected_specs_sha256=registration["specs_sha256"],
                    expected_code_hashes=legacy_receipt["code_hashes"],
                ),
                (True, "OK"),
                spec.model_id,
            )

    def test_resume_registration_and_metrics_append_are_fail_closed(self) -> None:
        import torch_pilot

        expected = {
            "mode": "full", "epochs": 400, "manifest_sha256": "a" * 64,
            "plan_sha256": torch_pilot.FULL_PLAN_SHA, "code_hashes": {"x": "b" * 64},
            "execution_backend": "torch_cuda", "parity_verified": True,
            "native_sha256": "c" * 64, "git_commit": "d" * 40, "run_pin": "e" * 64,
        }
        torch_pilot._verify_full_registration(expected, expected)
        for field in ("code_hashes", "plan_sha256", "manifest_sha256"):
            bad = {**expected, field: "0" * 64}
            with self.assertRaisesRegex(RuntimeError, "registration mismatch"):
                torch_pilot._verify_full_registration(bad, expected)

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "metrics.jsonl"
            row = {
                "utc": "2026-12-23T00:00:00+00:00", "mode": "full", "block": 0,
                "dataset": "WN18RR", "pair_idx": 2, "epoch": 1, "epochs_total": 400,
                "batch_models": 2, "loss_min": 1.25, "loss_mean": 1.5,
                "loss_max": 1.75, "losses": {"m0": 1.25, "m1": 1.75},
                "epoch_s": 0.2, "cuda_s_cum": 0.1, "host_wait_s_cum": 0.05,
                "ram_check_s_cum": 0.01, "max_launch_s": 0.001, "workers": 2,
                "ram_free_gb": 4.0, "disk_free_gb": 13.0, "peak_alloc_mb": 128.0,
                "peak_res_mb": 256.0, "completed_models_total": 0,
                "planned_models_total": 168, "host_probe_respawns": 0, "resumed": False,
            }
            with torch_pilot.MetricsJSONL(path) as metrics:
                metrics.append(row)
            with torch_pilot.MetricsJSONL(path) as metrics:
                metrics.append({**row, "epoch": 2, "resumed": True})
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0]), row)
            self.assertIs(json.loads(lines[1])["resumed"], True)
            before = path.read_bytes()
            path.write_bytes(before[:-1])
            malformed = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "Incomplete metrics"):
                torch_pilot.MetricsJSONL(path)
            self.assertEqual(path.read_bytes(), malformed)

    def test_full_receipt_resume_checks_hashes_and_tampering(self) -> None:
        import torch_pilot

        spec = torch_pilot.full_specs()[0]
        code_hashes = {"runner": "1" * 64}
        run_pin = "2" * 64
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            runner_p3.commit_model_atomic(
                out, spec, run_pin, e=np.zeros((8, 64)), r=np.zeros((3, 64)),
                loss_history=np.zeros(400), entity_ids=[f"e{i}" for i in range(8)],
                schedule_sha256="3" * 64, execution_backend="torch_cuda",
                gpu_parity_claimed=True, parity_verified=True, seconds=1.0,
                max_launch_s=0.01, code_hashes=code_hashes,
                manifest_sha256=runner_p3.EXPECTED_R3_MANIFEST_SHA,
                specs_sha256=torch_pilot.FULL_PLAN_SHA,
                git_commit="f3c4d7cc70e42cd929303339db4647dce6d49f27",
            )
            args = dict(
                expected_backend="torch_cuda",
                expected_manifest_sha256=runner_p3.EXPECTED_R3_MANIFEST_SHA,
                expected_specs_sha256=torch_pilot.FULL_PLAN_SHA,
                expected_code_hashes=code_hashes,
            )
            self.assertEqual(runner_p3.verify_model_receipt(out, spec, run_pin, **args), (True, "OK"))
            self.assertEqual(
                runner_p3.verify_model_receipt(out, spec, run_pin, **{**args, "expected_code_hashes": {}})[1],
                "code_hashes_mismatch",
            )
            self.assertEqual(
                runner_p3.verify_model_receipt(out, spec, run_pin, **{**args, "expected_specs_sha256": "4" * 64})[1],
                "specs_sha_mismatch",
            )
            _, receipt_path = runner_p3.model_paths(out, spec.model_id)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt["max_launch_s"] = 0.02
            receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
            self.assertEqual(runner_p3.verify_model_receipt(out, spec, run_pin, **args)[1],
                             "receipt_body_hash_mismatch")

    def test_external_out_dir_probes_its_own_filesystem(self) -> None:
        if not Path("/mnt/c").is_dir():
            self.skipTest("WSL C drive mount unavailable")
        target = Path("/mnt/c") / "temporary" / "p3_full168_r1"
        with patch.object(runner_p3, "_windows_host_ram", return_value=(16 * 1024**3, 4 * 1024**3)):
            info = runner_p3.query_resources(target)
        self.assertEqual(Path(info["target_probe"]), Path("/mnt/c"))
        self.assertGreater(info["disk_free_gb"], 10)

    def test_metrics_loss_values_are_exact_and_do_not_touch_rng(self) -> None:
        import torch_pilot

        rng = np.random.default_rng(77)
        before = rng.bit_generator.state
        history = np.asarray([0.125, 0.25], dtype=np.float64)
        row = {
            "utc": "2026-12-23T00:00:00+00:00", "mode": "full", "block": 0,
            "pair_idx": 1, "host_probe_respawns": 0,
            "dataset": "WN18RR", "epoch": 1, "epochs_total": 400,
            "batch_models": 2, "loss_min": 0.125, "loss_mean": 0.1875,
            "loss_max": 0.25, "losses": {"a": float(history[0]), "b": float(history[1])},
            "epoch_s": 0.2, "cuda_s_cum": 0.1, "host_wait_s_cum": 0.05,
            "ram_check_s_cum": 0.01, "max_launch_s": 0.001, "workers": 2,
            "ram_free_gb": 4.0, "disk_free_gb": 13.0, "peak_alloc_mb": 128.0,
            "peak_res_mb": 256.0, "completed_models_total": 0,
            "planned_models_total": 168,
        }
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "m.jsonl"
            with patch.object(torch_pilot.os, "fsync", wraps=os.fsync) as sync:
                with torch_pilot.MetricsJSONL(path) as metrics:
                    metrics.append(row)
                sync.assert_called_once()
            logged = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(list(logged["losses"].values()), history.tolist())
        self.assertEqual(rng.bit_generator.state, before)

    def test_engine_negative_guards(self) -> None:
        g = _fixture_graph()
        j1 = engine_p3.job(g, init_seed=13, neg_seed=13, batch_seed=13, domain="d")
        j_dup = engine_p3.job(g, init_seed=13, neg_seed=13, batch_seed=13, domain="d")
        with self.assertRaises(ValueError):
            engine_p3.validate_batch_jobs([j1, j_dup])

        j_slot = engine_p3.job(g, init_seed=13, neg_seed=13, batch_seed=13, domain="d2", neg_mode="slot_indexed")
        with self.assertRaises(ValueError):
            engine_p3.validate_batch_jobs([j_slot], allow_slot_indexed=False)

        j_slot_split = engine_p3.job(g, init_seed=13, neg_seed=37, batch_seed=13, domain="d3", neg_mode="slot_indexed")
        with self.assertRaises(ValueError):
            engine_p3.validate_batch_jobs([j_slot_split], allow_slot_indexed=True)

        with self.assertRaises(ValueError):
            engine_p3.validate_batch_jobs([j1, j_slot], allow_slot_indexed=True)

        with self.assertRaises(ValueError):
            engine_p3.assert_edge_keyed_comparison("edge_keyed", "slot_indexed")
        with self.assertRaises(ValueError):
            engine_p3.assert_edge_keyed_comparison("slot_indexed", "slot_indexed")

        with self.assertRaises(ValueError):
            engine_p3.job(g, init_seed=13, neg_seed=13, batch_seed=13, domain="d", neg_mode="bogus")

    def test_dry_plan_168_deterministic_specs_sha256_and_policy(self) -> None:
        plan_a = runner_p3.build_plan_168()
        plan_b = runner_p3.build_plan_168()
        sha_a = runner_p3.compute_specs_sha256(plan_a)
        sha_b = runner_p3.compute_specs_sha256(plan_b)
        self.assertEqual(sha_a, sha_b)
        self.assertEqual(sha_a, EXPECTED_SPECS_168_SHA256)

        self.assertEqual(len(plan_a), 168)
        self.assertEqual(len({s.model_id for s in plan_a}), 168)
        self.assertEqual(len({s.key_5tuple() for s in plan_a}), 168)
        self.assertTrue(all(s.dataset_variant in ("WN18RR_7320", "FACT_822") for s in plan_a))
        self.assertTrue(all(s.block_id in (0, 1, 2, 3) for s in plan_a))
        self.assertTrue(all(s.seed_pairs_overlapping is True for s in plan_a))
        self.assertTrue(all(s.seed_role in ("t0", "t1") for s in plan_a))
        self.assertTrue(all(s.neg_mode == "edge_keyed" for s in plan_a))
        self.assertTrue(all("1170" not in s.graph_variant for s in plan_a))
        self.assertTrue(all(s.dim == 64 and s.epochs == 400 and s.dtype == "float64" for s in plan_a))

        # CLI dry-plan matches exact specs_sha256 and manifest_sha256
        res = subprocess.run(
            [
                sys.executable,
                "-B",
                str(HERE / "runner_p3.py"),
                "--mode",
                "dry-plan",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        doc = json.loads(res.stdout)
        self.assertEqual(doc["schema_version"], "p3_phase2_v1")
        self.assertEqual(doc["specs_sha256"], EXPECTED_SPECS_168_SHA256)
        self.assertEqual(doc["manifest_sha256"], runner_p3.EXPECTED_R3_MANIFEST_SHA)
        self.assertTrue(doc["seed_pairs_overlapping"])
        self.assertFalse(doc["wn18rr_1170_included"])
        self.assertFalse(doc["gpu_executed"])
        self.assertFalse(doc["pilot_executed"])

        # Negative cases
        with self.assertRaises(ValueError):
            runner_p3.build_plan_168(include_1170=True)
        for bad_var in ("", "WN18RR_G0", "FACT_1184", "RELATION", "unknown"):
            with self.assertRaises(ValueError):
                runner_p3.validate_dataset_variant(bad_var)
        with self.assertRaises(ValueError):
            runner_p3.validate_dataset_variant("WN18RR_1170", allow_ram_only=False)

        bad = list(plan_a)
        bad[1] = replace(bad[0], model_id="UNIQUE_ID")
        with self.assertRaises(ValueError):
            runner_p3.validate_plan(bad)

        wn_eb = next(s for s in plan_a if s.dataset_variant == "WN18RR_7320" and s.arm == "P3-Edge-Base")
        wn_er = next(s for s in plan_a if s.dataset_variant == "WN18RR_7320" and s.arm == "P3-Edge-Retrain")
        fa_eb = next(s for s in plan_a if s.dataset_variant == "FACT_822" and s.arm == "P3-Edge-Base")
        fa_er = next(s for s in plan_a if s.dataset_variant == "FACT_822" and s.arm == "P3-Edge-Retrain")
        runner_p3.validate_h1_comparison_policy(wn_eb, wn_er, use_causal_threshold=True)
        with self.assertRaises(ValueError):
            runner_p3.validate_h1_comparison_policy(fa_eb, fa_er, use_causal_threshold=True)
        wn_1170 = replace(wn_eb, dataset_variant="WN18RR_1170", graph_variant="WN18RR_1170")
        with self.assertRaises(ValueError):
            runner_p3.validate_h1_comparison_policy(wn_1170, wn_er)

        for bad_path in ("data/locked_test/x", "foo/T07/bar", "research_notes/D6-D10.md"):
            with self.assertRaises(ValueError):
                runner_p3.check_forbidden_paths([bad_path])
        for prot in runner_p3.PROTECTED_DIRS:
            with self.assertRaises(ValueError):
                runner_p3.check_not_protected_output(REPO_ROOT / prot)

        tracker = runner_p3.StopTracker(max_rounds=2)
        tracker.record_failure("round 1")
        tracker.record_success()
        tracker.record_failure("round 1 again")
        with self.assertRaises(RuntimeError):
            tracker.record_failure("round 2 -> STOP")

    def test_graphs_p3_audit_negative_tuple(self) -> None:
        base = {("a", "r", "b"), ("c", "r", "d")}
        rewired = {("a", "r", "d"), ("c", "r", "b")}
        protected: set[str] = set()
        ev = {"a"}
        good_tuple = (0, 2, 4, 1, 0, 0, 0, 0, 0)
        good_hash = graphs_p3.graph_hash(rewired)
        got_t, got_h = graphs_p3.audit_rewire(base, rewired, protected, ev, good_tuple, good_hash)
        self.assertEqual((got_t, got_h), (good_tuple, good_hash))
        for idx in range(9):
            mut = list(good_tuple)
            mut[idx] += 1
            with self.assertRaises(ValueError):
                graphs_p3.audit_rewire(base, rewired, protected, ev, tuple(mut), good_hash)

    def test_runner_cli_blocks_unapproved_gpu_run(self) -> None:
        res = subprocess.run(
            [sys.executable, "-B", str(HERE / "runner_p3.py"), "--mode", "run"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("GPU run blocked", res.stderr + res.stdout)


class TestP3CheckpointSchemaAndResume(unittest.TestCase):
    @unittest.skipUnless(hasattr(sys, "monitoring"), "Python 3.12 native parity observer")
    def test_native_epoch_observer_cpu(self) -> None:
        import torch_pilot

        jobs = [engine.job(_fixture_graph(), seed, f"fixture|{seed}") for seed in (13, 37, 101)]
        with (
            patch.object(runner_p3, "_wsl2", return_value=True),
            patch.object(torch_pilot.backend, "_resources", return_value={"ram_free_gb": 3}) as probe,
        ):
            with (
                torch_pilot.native_epoch_checks(HERE, engine.schedule, 3) as samples,
                engine.stream(jobs, 20, 0) as (_, stream),
            ):
                self.assertEqual(len(list(stream)), 20)
            self.assertEqual(len(samples), 20)
            self.assertEqual(probe.call_count, 20)
            probe.side_effect = RuntimeError("low RAM")
            with (
                self.assertRaisesRegex(RuntimeError, "low RAM"),
                torch_pilot.native_epoch_checks(HERE, engine.schedule, 3),
                engine.stream(jobs, 20, 0) as (_, stream),
            ):
                next(stream)
            self.assertIsNone(sys.monitoring.get_tool(3))

    def test_wsl_windows_host_resource_gate(self) -> None:
        with patch.object(runner_p3, "_wsl2", return_value=True), patch.object(
            subprocess, "check_output"
        ) as probe:
            for free_bytes in (2 * 1024**3 - 1, 2 * 1024**3):
                probe.return_value = json.dumps({"total": 16 * 1024**3, "free": free_bytes})
                if free_bytes < 2 * 1024**3:
                    with self.assertRaisesRegex(RuntimeError, "Insufficient free RAM"):
                        runner_p3.check_resources(HERE, min_disk_gb=0)
                else:
                    self.assertEqual(runner_p3.check_resources(HERE, min_disk_gb=0)["ram_free_gb"], 2)
            self.assertIn("powershell.exe", probe.call_args.args[0][0])
            for bad in (None, -1, True, 17 * 1024**3, "2097152"):
                probe.return_value = json.dumps({"total": 16 * 1024**3, "free": bad})
                with self.assertRaises(RuntimeError):
                    runner_p3.query_resources(HERE)
            probe.side_effect = subprocess.TimeoutExpired("powershell.exe", 15)
            with self.assertRaises(subprocess.TimeoutExpired):
                runner_p3.check_resources(HERE)
        with (
            patch.object(runner_p3, "query_resources", return_value={"disk_free_gb": 12, "ram_free_gb": None}),
            self.assertRaises(RuntimeError),
        ):
            runner_p3.check_resources(HERE)

    def test_pilot_plan_and_dirty_git_gate(self) -> None:
        import torch_pilot

        full = runner_p3.build_plan_168()
        subset = torch_pilot.pilot_specs()
        self.assertEqual(subset, [replace(s, epochs=20) for s in full if s.block_id == s.pair_idx == 0])
        self.assertEqual(runner_p3.compute_specs_sha256(full), EXPECTED_SPECS_168_SHA256)
        self.assertEqual(
            runner_p3.compute_specs_sha256(subset),
            "8fc673f18bcf3441b8ad49a6a5ac7db1bdd12267785efcea42d3f9d5fe1b2687",
        )
        with tempfile.TemporaryDirectory() as td, patch.object(
            torch_pilot, "git_status", return_value=["?? untracked"]
        ):
            out = Path(td)
            with self.assertRaisesRegex(RuntimeError, "dirty"):
                torch_pilot.check_git(out, "preflight")
            event = json.loads((out / "git_preflight.json").read_text())
            self.assertIs(event["dirty_state"], True)
            self.assertEqual(event["status"], ["?? untracked"])

    def test_torch_receipt_bounds_and_seal_adapter(self) -> None:
        import torch_pilot

        specs = torch_pilot.pilot_specs()
        spec = specs[0]
        ids = [f"fixture-{i:04d}" for i in range(256)]
        rng = np.random.default_rng(13)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)

            def commit(s: runner_p3.ModelSpec, seconds: float) -> None:
                runner_p3.commit_model_atomic(
                    out, s, "cpu-contract-test", e=rng.normal(size=(256, 64)),
                    r=rng.normal(size=(11, 64)), loss_history=np.zeros(20), entity_ids=ids,
                    schedule_sha256="0" * 64, execution_backend="torch_cuda", seconds=1.0,
                    max_launch_s=seconds, code_hashes=engine_p3.verify_pinned_sources(),
                    specs_sha256=runner_p3.compute_specs_sha256(specs),
                )

            for invalid in (0, -1, 21, 400, True, 20.0):
                with self.assertRaisesRegex(ValueError, "epochs"):
                    commit(replace(spec, epochs=invalid), 0.1)
            self.assertEqual(list(out.iterdir()), [])
            commit(spec, 0.1)
            ckpt, rec = runner_p3.model_paths(out, spec.model_id)
            original = json.loads(rec.read_text())
            self.assertEqual(original["kernel_max_seconds"], original["max_launch_s"])
            runner_p3.load_p3_checkpoint(ckpt)
            for invalid in (0, -1, 21, 400, True, 20.0, 19):
                body = {**original, "spec": {**original["spec"], "epochs": invalid}}
                del body["receipt_body_sha256"]
                body["receipt_body_sha256"] = runner_p3._sha256_json(body)
                rec.write_text(json.dumps(body))
                with self.assertRaisesRegex(RuntimeError, "epochs"):
                    runner_p3.load_p3_checkpoint(ckpt)
            for invalid in (None, False, "0.1", 0.2, 1.5):
                body = {**original, "kernel_max_seconds": invalid}
                del body["receipt_body_sha256"]
                body["receipt_body_sha256"] = runner_p3._sha256_json(body)
                rec.write_text(json.dumps(body))
                with self.assertRaisesRegex(RuntimeError, "unsafe_launch_time"):
                    runner_p3.load_p3_checkpoint(ckpt)
                self.assertEqual(
                    runner_p3.verify_model_receipt(out, spec, "cpu-contract-test", expected_backend="torch_cuda"),
                    (False, "unsafe_launch_time"),
                )
            rec.write_text(json.dumps(original))
            # Even an internally consistent over-limit checkpoint must fail.
            with np.load(ckpt, allow_pickle=False) as pack:
                arrays = {key: pack[key] for key in pack.files}
            arrays.update(epochs=np.asarray(21, dtype=np.int64), loss_history=np.zeros(21))
            over = out / "over.npz"
            np.savez(over, **arrays)
            body = {
                **original, "spec": {**original["spec"], "epochs": 21},
                "checkpoint_file": over.name, "checkpoint_size_bytes": over.stat().st_size,
                "checkpoint_sha256": runner_p3._sha256_file(over),
                "payload_sha256": runner_p3.payload_sha256(arrays),
                "binding_sha256": replace(spec, epochs=21).binding_sha256("cpu-contract-test"),
                "shapes": {**original["shapes"], "loss_history": [21]},
            }
            del body["receipt_body_sha256"]
            body["receipt_body_sha256"] = runner_p3._sha256_json(body)
            over.with_suffix(".receipt.json").write_text(json.dumps(body))
            with self.assertRaisesRegex(RuntimeError, "invalid_torch_(epochs|plan)"):
                runner_p3.load_p3_checkpoint(over)
            seal = REPO_ROOT.parent / "seal" / "research_notes/M2-EXT-P3"
            if not (seal / "analysis_h1_h5/adapter.py").is_file():
                self.skipTest("Sibling seal adapter unavailable")
            with patch.object(sys, "path", [str(seal), *sys.path]):
                from analysis_h1_h5 import adapter

            self.assertEqual(Path(adapter.__file__).resolve(), (seal / "analysis_h1_h5/adapter.py").resolve())
            other = next(s for s in specs if s.dataset == spec.dataset and s.arm == "P3-FullRetrain")
            commit(other, 0.25)
            ckpt1, rec1 = runner_p3.model_paths(out, other.model_id)
            left = adapter.load_checkpoint_npz(ckpt, metadata_path=rec)
            right = adapter.load_checkpoint_npz(ckpt1, metadata_path=rec1)
            roles = [adapter.expected_entity_role(e) for e in ids]
            record, _ = adapter.align_checkpoint_pair(left, right, roles)
            self.assertEqual(record.kernel_max_seconds, 0.25)

    def test_p3_phase2_v1_fixture_export_load_and_lineage_rejections(self) -> None:
        g = _fixture_graph()
        ghash = graphs_p3.graph_hash(g["triples"])
        plan = runner_p3.build_plan_168(
            epochs=3,
            graph_hashes={
                "WN18RR_G0": ghash,
                "WN18RR_7320": ghash,
                "FACT_G0": ghash,
                "FACT_822": ghash,
            },
        )
        specs_sha = runner_p3.compute_specs_sha256(plan)
        spec = plan[0]
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "export_fixture"
            ckpt_path, rec_path, rec = runner_p3.export_fixture_checkpoint(
                out_dir,
                spec,
                g["entities"],
                len(g["relations"]),
                specs_sha256=specs_sha,
            )
            loaded = runner_p3.load_p3_checkpoint(ckpt_path, verify_receipt=True, expected_run_pin="fixture-pin-v1")
            self.assertEqual(loaded["schema_version"], "p3_phase2_v1")
            self.assertEqual(loaded["dataset_variant"], "WN18RR_7320")
            self.assertEqual(loaded["arm"], spec.arm)
            self.assertEqual(loaded["block_id"], 0)
            self.assertEqual(loaded["pair_idx"], 0)
            self.assertEqual(loaded["seed_pair"], [13, 37])
            self.assertEqual(loaded["seed_role"], "t0")
            self.assertEqual(loaded["seed"], 13)
            self.assertIs(loaded["seed_pairs_overlapping"], True)
            self.assertEqual(loaded["neg_mode"], "edge_keyed")
            self.assertEqual(loaded["graph_json_sha256"], ghash)
            self.assertEqual(loaded["manifest_sha256"], runner_p3.EXPECTED_R3_MANIFEST_SHA)
            self.assertEqual(loaded["specs_sha256"], specs_sha)
            self.assertEqual(len(loaded["git_commit"]), 40)
            self.assertFalse(loaded["created_at_utc"].startswith("1970"))
            self.assertIs(loaded["parity_verified"], False)
            self.assertEqual(loaded["entity_ids"], g["entities"])
            self.assertEqual(loaded["E"].shape, (len(g["entities"]), 64))
            self.assertEqual(loaded["R"].shape, (len(g["relations"]), 64))
            self.assertEqual(loaded["loss_history"].shape, (3,))
            self.assertEqual(loaded["final_loss"], float(loaded["loss_history"][-1]))
            self.assertEqual(rec["schema_version"], "p3_phase2_v1")
            self.assertTrue(rec_path.is_file())

            # Lineage and schema negative rejections
            valid_git = loaded["git_commit"]
            valid_ts = loaded["created_at_utc"]
            valid_sha = runner_p3.EXPECTED_R3_MANIFEST_SHA
            for bad_git in ("", "UNSPECIFIED", "unknown", "1234", "Z" * 40):
                with self.assertRaises(ValueError):
                    runner_p3.validate_git_commit(bad_git)
            for bad_ts in ("", "UNSPECIFIED", "1970-01-01T00:00:00Z", "2026-12-23T00:00:00", "2026-12-23T00:00:00+07:00"):
                with self.assertRaises(ValueError):
                    runner_p3.validate_created_at_utc(bad_ts)
            for bad_sha in ("", "UNSPECIFIED", "abc", "G" * 64):
                with self.assertRaises(ValueError):
                    runner_p3.validate_sha256_hex(bad_sha, "manifest_sha256")
            with self.assertRaises(ValueError):
                runner_p3.validate_entity_ids(list(reversed(g["entities"])), len(g["entities"]))
            with self.assertRaises(ValueError):
                runner_p3.validate_entity_ids(g["entities"][:-1], len(g["entities"]))
            with self.assertRaises(ValueError):
                runner_p3.commit_model_atomic(
                    out_dir / "bad_lineage",
                    spec,
                    "pin",
                    e=loaded["E"],
                    r=loaded["R"],
                    loss_history=loaded["loss_history"],
                    entity_ids=g["entities"],
                    schedule_sha256="0" * 64,
                    execution_backend="cpu_fixture_export_only",
                    parity_verified="true",  # type: ignore[arg-type]
                    seconds=0.0,
                    max_launch_s=0.0,
                    code_hashes={},
                    manifest_sha256=valid_sha,
                    specs_sha256=specs_sha,
                    git_commit=valid_git,
                    created_at_utc=valid_ts,
                )
            with self.assertRaises(ValueError):
                runner_p3.commit_model_atomic(
                    out_dir / "bad_lineage2",
                    spec,
                    "pin",
                    e=loaded["E"],
                    r=loaded["R"],
                    loss_history=loaded["loss_history"],
                    entity_ids=g["entities"],
                    schedule_sha256="0" * 64,
                    execution_backend="cpu_fixture_export_only",
                    seconds=0.0,
                    max_launch_s=0.0,
                    code_hashes={},
                    manifest_sha256=valid_sha,
                    specs_sha256=specs_sha,
                    git_commit="UNSPECIFIED",
                    created_at_utc="1970-01-01T00:00:00Z",
                )

    def test_smoke_7_arms_resume_and_tamper_detection(self) -> None:
        g = _fixture_graph()
        ghash = graphs_p3.graph_hash(g["triples"])
        epochs = 3
        plan_full = runner_p3.build_plan_168(
            epochs=epochs,
            graph_hashes={
                "WN18RR_G0": ghash,
                "WN18RR_7320": ghash,
                "FACT_G0": ghash,
                "FACT_822": ghash,
            },
        )
        specs = [
            s
            for s in plan_full
            if s.dataset_variant == "WN18RR_7320" and s.block_id == 0 and s.pair_idx == 0
        ]
        self.assertEqual(len(specs), 7)
        specs_sha = runner_p3.compute_specs_sha256(specs)
        graph_lookup = {"WN18RR_G0": g, "WN18RR_7320": g}
        run_pin = "smoke-pin-001"
        code_hashes = engine_p3.verify_pinned_sources()

        def cpu_trainer(j: engine_p3.Job, ep: int):
            e, r, loss, info = engine_p3.train_cpu([j], ep)
            return e[0], r[0], loss[0], info

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "smoke_run"
            r1 = runner_p3.run_models_with_resume(
                out_dir,
                specs,
                run_pin,
                graph_lookup,
                cpu_trainer,
                expected_backend="cpu_fixture_only",
                code_hashes=code_hashes,
                specs_sha256=specs_sha,
            )
            self.assertEqual((r1["executed"], r1["skipped_verified"]), (7, 0))

            r2 = runner_p3.run_models_with_resume(
                out_dir,
                specs,
                run_pin,
                graph_lookup,
                cpu_trainer,
                expected_backend="cpu_fixture_only",
                code_hashes=code_hashes,
                specs_sha256=specs_sha,
            )
            self.assertEqual((r2["executed"], r2["skipped_verified"]), (0, 7))
            with self.assertRaisesRegex(RuntimeError, "code_hashes_mismatch"):
                runner_p3.run_models_with_resume(
                    out_dir, specs, run_pin, graph_lookup, cpu_trainer,
                    expected_backend="cpu_fixture_only", code_hashes={**code_hashes, "changed.py": "1" * 64},
                    specs_sha256=specs_sha,
                )

            models_dir = out_dir / "models"
            target_spec = specs[0]
            ckpt, rec = runner_p3.model_paths(models_dir, target_spec.model_id)
            orig_rec_bytes = rec.read_bytes()
            orig_ckpt_bytes = ckpt.read_bytes()

            for invalid in ("0.01", True, None, 1.5):
                body = json.loads(orig_rec_bytes)
                del body["receipt_body_sha256"]
                body.update(execution_backend="torch_cuda", max_launch_s=invalid)
                body["receipt_body_sha256"] = runner_p3._sha256_json(body)
                rec.write_text(json.dumps(body), encoding="utf-8")
                self.assertEqual(
                    runner_p3.verify_model_receipt(
                        models_dir, target_spec, run_pin,
                        expected_backend="torch_cuda", expected_code_hashes=code_hashes,
                    ),
                    (False, "unsafe_launch_time"),
                )
            rec.write_bytes(orig_rec_bytes)

            rec_obj = json.loads(orig_rec_bytes.decode("utf-8"))
            rec_obj["seconds"] = 999.0
            rec.write_text(json.dumps(rec_obj), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "receipt_body_hash_mismatch"):
                runner_p3.run_models_with_resume(
                    out_dir, specs, run_pin, graph_lookup, cpu_trainer,
                    expected_backend="cpu_fixture_only", code_hashes=code_hashes,
                    specs_sha256=specs_sha,
                )
            rec.write_bytes(orig_rec_bytes)

            with self.assertRaisesRegex(RuntimeError, "binding_mismatch"):
                runner_p3.run_models_with_resume(
                    out_dir, specs, "wrong-pin", graph_lookup, cpu_trainer,
                    expected_backend="cpu_fixture_only", code_hashes=code_hashes,
                    specs_sha256=specs_sha,
                )

            ckpt.write_bytes(orig_ckpt_bytes[:-1] + bytes([orig_ckpt_bytes[-1] ^ 1]))
            with self.assertRaisesRegex(RuntimeError, "checkpoint_sha_mismatch"):
                runner_p3.run_models_with_resume(
                    out_dir, specs, run_pin, graph_lookup, cpu_trainer,
                    expected_backend="cpu_fixture_only", code_hashes=code_hashes,
                    specs_sha256=specs_sha,
                )
            ckpt.write_bytes(orig_ckpt_bytes)

            rec.unlink()
            with self.assertRaisesRegex(RuntimeError, "orphan_checkpoint_without_receipt"):
                runner_p3.run_models_with_resume(
                    out_dir, specs, run_pin, graph_lookup, cpu_trainer,
                    expected_backend="cpu_fixture_only", code_hashes=code_hashes,
                    specs_sha256=specs_sha,
                )
            rec.write_bytes(orig_rec_bytes)

            # Tampered lineage inside receipt with re-signed body -> still rejected
            rec_obj = json.loads(orig_rec_bytes.decode("utf-8"))
            rec_obj["git_commit"] = "UNSPECIFIED"
            body = {k: v for k, v in rec_obj.items() if k != "receipt_body_sha256"}
            rec_obj["receipt_body_sha256"] = runner_p3._sha256_json(body)
            rec.write_text(json.dumps(rec_obj), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "invalid_lineage"):
                runner_p3.run_models_with_resume(
                    out_dir, specs, run_pin, graph_lookup, cpu_trainer,
                    expected_backend="cpu_fixture_only", code_hashes=code_hashes,
                    specs_sha256=specs_sha,
                )
            rec.write_bytes(orig_rec_bytes)

            # Unsafe WDDM launch time rejected for cuda backend
            with self.assertRaisesRegex(RuntimeError, "Unsafe WDDM"):
                runner_p3.commit_model_atomic(
                    models_dir,
                    replace(target_spec, model_id="BAD_WDDM"),
                    run_pin,
                    e=np.zeros((2, 64), dtype=np.float64),
                    r=np.zeros((1, 64), dtype=np.float64),
                    loss_history=np.zeros((epochs,), dtype=np.float64),
                    entity_ids=["a", "b"],
                    schedule_sha256="0" * 64,
                    execution_backend="cuda",
                    seconds=1.0,
                    max_launch_s=1.5,
                    code_hashes=code_hashes,
                    specs_sha256=specs_sha,
                )

            nan_e = np.zeros((2, 64), dtype=np.float64)
            nan_e[0, 0] = np.nan
            with self.assertRaises(ValueError):
                runner_p3.commit_model_atomic(
                    models_dir,
                    replace(target_spec, model_id="BAD_NAN"),
                    run_pin,
                    e=nan_e,
                    r=np.zeros((1, 64), dtype=np.float64),
                    loss_history=np.zeros((epochs,), dtype=np.float64),
                    entity_ids=["a", "b"],
                    schedule_sha256="0" * 64,
                    execution_backend="cpu_fixture_only",
                    seconds=1.0,
                    max_launch_s=0.0,
                    code_hashes=code_hashes,
                    specs_sha256=specs_sha,
                )

    def test_r2_and_r3_manifests_remain_intact(self) -> None:
        def sha(p: Path) -> str:
            return hashlib.sha256(p.read_bytes()).hexdigest()

        r2 = REPO_ROOT / "outputs/m2_ext_p3/phase0_20261222_r2"
        self.assertEqual(sha(r2 / "protocol.md"), graphs_p3.EXPECTED_R2_PROTOCOL_SHA)
        self.assertEqual(sha(r2 / "inventory.json"), graphs_p3.EXPECTED_R2_INVENTORY_SHA)
        self.assertEqual(sha(r2 / "manifest.json"), graphs_p3.EXPECTED_R2_MANIFEST_SHA)

        r3_tracked = REPO_ROOT / "research_notes/M2-EXT-P3/phase0_r3/manifest.json"
        r3_out = REPO_ROOT / "outputs/m2_ext_p3/phase0_20261223_r3/manifest.json"
        self.assertEqual(sha(r3_tracked), runner_p3.EXPECTED_R3_MANIFEST_SHA)
        self.assertEqual(sha(r3_out), runner_p3.EXPECTED_R3_MANIFEST_SHA)


if __name__ == "__main__":
    unittest.main(verbosity=2)
