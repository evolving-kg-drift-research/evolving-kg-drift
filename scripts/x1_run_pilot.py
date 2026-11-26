"""Verify the locked X1 sample, check annotation agreement, or exercise Dev offline."""

from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.gemini_capture import API_VERSION, X1_TEMPERATURE_ZERO_MODEL, request_payload  # noqa: E402
from kg_pipeline.hashing import sha256_file, sha256_json, utc_now_iso  # noqa: E402
from kg_pipeline.rebuild_artifacts import RebuildBlocked  # noqa: E402
from kg_pipeline.storage import exclusive_artifact_lock, read_json, write_json_immutable  # noqa: E402
from kg_pipeline.x1_capture import capture, verified_body  # noqa: E402
from kg_pipeline.x1_gold import build_locked_extractor_config, preflight_gold_from_pilot, run_gold_evaluation  # noqa: E402
from kg_pipeline.x1_scoring import read_gold, score  # noqa: E402
from inspect_m2_inputs import provenance  # noqa: E402

PILOT = ROOT / "outputs/x1_reextraction_pilot"
SAMPLE = PILOT / "20261118T054022Z_c4f94cf0"
CONFIG = ROOT / "configs/x1_reextraction_pilot_v34.yaml"
GUIDELINE = ROOT / "docs/x1_gold_annotation_guideline_v1.md"
ONTOLOGY = ROOT / "config/ontology_v1_1.yaml"
AMENDMENT = ROOT / "amendments/AMEND-2026-002.yaml"
DEFAULT_PROMPT = PILOT / f"live_{SAMPLE.name}" / "dev/prompt_v3.txt"
V1_LOCAL_CLAIMS = ROOT / "data/evolving_kg_downstream_v3_1/tables/extracted_claims.parquet"
LOCKED_FILES = {
    CONFIG: "c4f94cf062bb34d77a4a5741bc6cbf67df5ffcc5f980be9630761253f6621a59",
    GUIDELINE: "dc5f8d218e283874ede2ccc41e1587d4f33f9e31922a6b1de77f93b90621e075",
    ONTOLOGY: "1ec42b00688541b8dbb3a4a1609f109f18760f2ce990421ef2e74784e1c92a61",
    SAMPLE / "run_manifest.json": "426c6fb29d2e632b28a33e914469f6a6969e7e11dda4b1991ffa8c41c15639d9",
}
ALLOCATIONS = {"dev": Counter(vnexpress=8, tuoitre=2), "gold": Counter(vnexpress=40, tuoitre=10)}


def verify_sample() -> tuple[dict[str, Any], dict[str, Any]]:
    for path, expected in LOCKED_FILES.items():
        if sha256_file(path) != expected:
            raise RebuildBlocked(f"X1 lock mismatch: {path.name}")
    run = read_json(SAMPLE / "run_manifest.json")
    allowed = {"sample_manifest.json", "frame_report.json", "gold_template.csv"}
    for split, counts in ALLOCATIONS.items():
        allowed.update(f"{split}/{split[0].upper()}{index:02}.txt" for index in range(1, counts.total() + 1))
    if run["outputs"].keys() != allowed:
        raise RebuildBlocked("X1 sample file inventory changed")
    for relative, expected in run["outputs"].items():
        path = SAMPLE / relative
        if path.resolve() != SAMPLE.resolve() / relative or sha256_file(path) != expected:
            raise RebuildBlocked(f"X1 sample file mismatch: {relative}")
    sample = read_json(SAMPLE / "sample_manifest.json")
    if sample["config_sha256"] != LOCKED_FILES[CONFIG] or run["config_hash"] != LOCKED_FILES[CONFIG]:
        raise RebuildBlocked("X1 sample belongs to a different registration")
    ids = set()
    for split, counts in ALLOCATIONS.items():
        rows = sample[split]
        if Counter(row["source"] for row in rows) != counts:
            raise RebuildBlocked(f"X1 sample allocation mismatch: {split}")
        if {row["file"] for row in rows} != {name for name in allowed if name.startswith(f"{split}/")}:
            raise RebuildBlocked(f"X1 split membership mismatch: {split}")
        for row in rows:
            if row["item_id"] in ids or len(verified_body(SAMPLE, split, row)) != row["chars"]:
                raise RebuildBlocked(f"X1 duplicated ID or article length mismatch: {row['file']}")
            ids.add(row["item_id"])
    return sample, {
        "sample_run": SAMPLE.name, "verified_files": len(allowed),
        "gold": len(sample["gold"]), "dev": len(sample["dev"]),
        "sample_manifest_sha256": run["outputs"]["sample_manifest.json"],
        "gold_missing_published_at": dict(Counter(row["source"] for row in sample["gold"] if not row["published_at"])),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify-sample")
    fixture = commands.add_parser("fixture-dev")
    fixture.add_argument("--run-id", required=True)
    fixture_gold = commands.add_parser("fixture-gold")
    fixture_gold.add_argument("--run-id", required=True)
    fixture_gold.add_argument("--prompt-path", type=Path, default=DEFAULT_PROMPT)
    fixture_gold.add_argument("--prompt-sha256", default="19a02ec5500138f5d43cde778fd915c1fb0b82126f6c1062faa924fb4648ba7d")
    gold_preflight = commands.add_parser("gold-preflight")
    gold_preflight.add_argument("--prompt-path", type=Path, default=DEFAULT_PROMPT)
    gold_preflight.add_argument("--gold-manifest", type=Path, default=None)
    run_gold = commands.add_parser("run-gold")
    run_gold.add_argument("--prompt-path", type=Path, default=DEFAULT_PROMPT)
    run_gold.add_argument("--gold-manifest", type=Path, required=True)
    agreement = commands.add_parser("agreement")
    agreement.add_argument("labeler_a", type=Path)
    agreement.add_argument("labeler_b", type=Path)
    args = parser.parse_args()
    try:
        sample, report = verify_sample()
        if args.command != "verify-sample":
            relations = list(yaml.safe_load(ONTOLOGY.read_text(encoding="utf-8"))["relations"])
        if args.command == "fixture-dev":
            if not re.fullmatch(r"fixture_[a-zA-Z0-9_-]{1,48}", args.run_id):
                raise RebuildBlocked("Use a distinct fixture_* run ID")
            run = PILOT / args.run_id
            if run.resolve() != PILOT.resolve() / args.run_id:
                raise RebuildBlocked("X1 fixture run must stay within the pilot output directory")
            row = sample["dev"][0]
            body = verified_body(SAMPLE, "dev", row)
            config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["extractor"]
            payload = request_payload(body, {**config, "relations": relations}, evidence_text=True)

            def fixture_transport(_payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
                return 200, {"modelVersion": "offline-fixture", "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"text": '{"claims": []}'}]}},
                ]}

            saved = capture(run, "fixture/" + row["file"], payload, body, relations,
                            transport=fixture_transport, reserve=lambda _: Decimal("0.041"))
            report.update(run_id=args.run_id, mode="OFFLINE_FIXTURE", requests_sent_to_provider=0,
                          fixture_result=saved)
            manifest_path = run / "run_manifest.json"
            outputs = {path.relative_to(run).as_posix(): sha256_file(path)
                       for path in sorted(run.rglob("*.json")) if path != manifest_path}
            manifest = {
                "stage": "x1_offline_fixture", "seed": None, **provenance(),
                "config_hash": LOCKED_FILES[CONFIG], "sample_manifest_sha256": report["sample_manifest_sha256"],
                "article_sha256": row["text_sha256"], "ontology_sha256": LOCKED_FILES[ONTOLOGY],
                "outputs": outputs, "requests_sent_to_provider": 0,
            }
            write_json_immutable(manifest_path, manifest)
        if args.command == "fixture-gold":
            if not re.fullmatch(r"fixture_gold_[a-zA-Z0-9_-]{1,48}", args.run_id):
                raise RebuildBlocked("Use a distinct fixture_gold_* run ID")
            run = PILOT / args.run_id
            if run.resolve() != PILOT.resolve() / args.run_id:
                raise RebuildBlocked("X1 fixture run must stay within the pilot output directory")
            prompt_path = args.prompt_path
            gold_csv = SAMPLE / "gold_adjudicated.csv"
            gold_locked = {
                **LOCKED_FILES,
                gold_csv: "b29f522b47f72df9ddca4ad2d76de4a4285c17ac067714961057c53a45471aef",
                AMENDMENT: sha256_file(AMENDMENT),
                prompt_path: args.prompt_sha256,
            }
            extractor_config, gold_relations, prompt_sha, resolved_sha = build_locked_extractor_config(
                CONFIG, prompt_path, ONTOLOGY, model=X1_TEMPERATURE_ZERO_MODEL,
            )

            def fixture_gold_transport(_payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
                return 200, {"modelVersion": X1_TEMPERATURE_ZERO_MODEL, "candidates": [
                    {"finishReason": "STOP", "content": {"parts": [{"text": '{"claims": []}'}]}},
                ]}

            gold_result = run_gold_evaluation(
                run,
                SAMPLE,
                sample["gold"],
                gold_csv,
                gold_relations,
                extractor_config,
                gold_locked,
                prompt_path=prompt_path,
                expected_resolved_config_sha256=resolved_sha,
                transport=fixture_gold_transport,
                reserve=lambda _: Decimal("0.041"),
                repeat_rows=sample["gold"][:10],
                v1_local_claims_parquet=V1_LOCAL_CLAIMS,
                require_v1_local_baseline=True,
                expected_model_version=X1_TEMPERATURE_ZERO_MODEL,
            )
            report.update(
                run_id=args.run_id,
                mode="OFFLINE_GOLD_FIXTURE",
                requests_sent_to_provider=0,
                prompt_sha256=prompt_sha,
                resolved_config_sha256=resolved_sha,
                gold_result=gold_result,
            )
            manifest_path = run / "run_manifest.json"
            outputs = {path.relative_to(run).as_posix(): sha256_file(path)
                       for path in sorted(run.rglob("*.json")) if path != manifest_path}
            manifest = {
                "stage": "x1_offline_gold_fixture", "seed": None, **provenance(),
                "config_hash": LOCKED_FILES[CONFIG], "resolved_config_sha256": resolved_sha,
                "prompt_sha256": prompt_sha, "sample_manifest_sha256": report["sample_manifest_sha256"],
                "gold_adjudicated_sha256": gold_locked[gold_csv], "ontology_sha256": LOCKED_FILES[ONTOLOGY],
                "outputs": outputs, "requests_sent_to_provider": 0,
            }
            write_json_immutable(manifest_path, manifest)
        if args.command == "gold-preflight":
            preflight = preflight_gold_from_pilot(
                live_run_dir=PILOT / f"live_{SAMPLE.name}",
                sample_dir=SAMPLE,
                gold_rows=sample["gold"],
                base_config_path=CONFIG,
                ontology_path=ONTOLOGY,
                amendment_path=AMENDMENT,
                prompt_path=args.prompt_path,
                base_locked_files=LOCKED_FILES,
                gold_freeze_manifest_path=args.gold_manifest,
                v1_local_claims_parquet=V1_LOCAL_CLAIMS,
            )
            report.update(mode="OFFLINE_GOLD_PREFLIGHT", requests_sent_to_provider=0, gold_preflight=preflight)
        if args.command == "run-gold":
            if args.gold_manifest is None:
                raise RebuildBlocked("X1_GOLD_FREEZE_MANIFEST_REQUIRED")
            live_run_dir = PILOT / f"live_{SAMPLE.name}"
            preflight = preflight_gold_from_pilot(
                live_run_dir=live_run_dir,
                sample_dir=SAMPLE,
                gold_rows=sample["gold"],
                base_config_path=CONFIG,
                ontology_path=ONTOLOGY,
                amendment_path=AMENDMENT,
                prompt_path=args.prompt_path,
                base_locked_files=LOCKED_FILES,
                gold_freeze_manifest_path=args.gold_manifest,
                allow_gold_resume=True,
                v1_local_claims_parquet=V1_LOCAL_CLAIMS,
            )
            if preflight["formal_freeze"] is not True:
                raise RebuildBlocked("X1_GOLD_FORMAL_FREEZE_REQUIRED")
            key = os.environ.get("GEMINI_API_KEY")
            if not key:
                raise RebuildBlocked("GEMINI_API_KEY is not configured in the process")

            registration = yaml.safe_load(CONFIG.read_bytes())
            floor = Decimal(registration["budget"]["worst_case_per_attempt_usd"])
            prices = preflight["pricing"]
            model_name = preflight["model"]
            endpoint = f"https://generativelanguage.googleapis.com/{API_VERSION}/models/{model_name}"
            headers = {"x-goog-api-key": key}
            last_generation = 0.0

            def post(action: str, data: dict[str, Any]) -> tuple[int, dict[str, Any]]:
                response = requests.post(
                    f"{endpoint}:{action}", headers=headers, json=data, timeout=120, allow_redirects=False,
                )
                if response.status_code != 200:
                    return response.status_code, {}
                try:
                    raw = response.json()
                except ValueError:
                    return response.status_code, {}
                return response.status_code, raw if isinstance(raw, dict) else {}

            def gold_transport(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
                nonlocal last_generation
                time.sleep(max(0.0, 6.1 - (time.monotonic() - last_generation)))
                last_generation = time.monotonic()
                return post("generateContent", payload)

            gold_dir = live_run_dir / "gold"

            def gold_reserve(request: dict[str, Any]) -> Decimal:
                try:
                    status, raw = post("countTokens", {"generateContentRequest": {"model": f"models/{model_name}", **request}})
                except requests.RequestException:
                    raise RebuildBlocked("X1_COUNT_TOKENS_TRANSPORT_ERROR") from None
                tokens = raw.get("totalTokens")
                if status != 200 or type(tokens) is not int or tokens <= 0:
                    raise RebuildBlocked(f"X1_COUNT_TOKENS_HTTP_{status}")
                schema = request["generationConfig"]["responseJsonSchema"]
                input_bound = tokens + len(json.dumps(schema, ensure_ascii=True).encode("utf-8")) + 1024
                output_bound = request["generationConfig"]["maxOutputTokens"]
                amount = max(floor, (Decimal(prices["input"]) * input_bound + Decimal(prices["output"]) * output_bound) / 1_000_000)
                payload_sha = sha256_json(request)
                tc_path = gold_dir / "token_counts" / f"{payload_sha}.json"
                if not tc_path.is_file():
                    write_json_immutable(tc_path, {
                        "payload_sha256": payload_sha, "counted_input_tokens": tokens,
                        "input_tokens_with_headroom": input_bound, "max_output_tokens": output_bound,
                        "reserved_usd_per_attempt": str(amount),
                    })
                return amount

            gold_csv = SAMPLE / "gold_adjudicated.csv"
            gold_locked = {
                **LOCKED_FILES,
                gold_csv: preflight["gold_adjudicated_sha256"],
                AMENDMENT: preflight["amendment_sha256"],
                args.prompt_path: preflight["prompt_sha256"],
            }
            extractor_config, gold_relations, _prompt_sha, resolved_sha = build_locked_extractor_config(
                CONFIG, args.prompt_path, ONTOLOGY, model=model_name,
            )
            with exclusive_artifact_lock(live_run_dir / "gold_stage"):
                gold_result = run_gold_evaluation(
                    live_run_dir,
                    SAMPLE,
                    sample["gold"],
                    gold_csv,
                    gold_relations,
                    extractor_config,
                    gold_locked,
                    prompt_path=args.prompt_path,
                    expected_resolved_config_sha256=resolved_sha,
                    transport=gold_transport,
                    reserve=gold_reserve,
                    hard_cap_usd=Decimal(registration["budget"]["hard_cap_usd"]),
                    prior_external_reserved_usd=Decimal(preflight["probe_reserved_usd"]),
                    max_attempts=int(registration["budget"]["planned_attempts_max"]),
                    repeat_rows=sample["gold"][:10],
                    repeat_attempts_reserved=10,
                    v1_local_claims_parquet=V1_LOCAL_CLAIMS,
                    require_v1_local_baseline=True,
                    expected_model_version=preflight["expected_model_version"],
                )
                gold_report = {
                    **provenance(),
                    "stage": "x1_gold_evaluation",
                    "created_at_real": utc_now_iso(),
                    "preflight": preflight,
                    "gold_result": gold_result,
                }
                write_json_immutable(gold_dir / "report.json", gold_report)
                report.update(mode="LIVE_GOLD_EVALUATION", gold_result=gold_result)
        if args.command == "agreement":
            if args.labeler_a.resolve() == args.labeler_b.resolve():
                raise RebuildBlocked("X1 agreement requires two independently prepared CSVs")
            bodies = {row["item_id"]: verified_body(SAMPLE, "gold", row) for row in sample["gold"]}
            paths = (args.labeler_a, args.labeler_b)
            hashes = [sha256_file(path) for path in paths]
            labels = [read_gold(path, set(bodies), set(relations), bodies=bodies) for path in paths]
            if [sha256_file(path) for path in paths] != hashes:
                raise RebuildBlocked("X1 annotation changed while being read")
            metrics = score(*labels)
            f1 = metrics["f1"]
            report.update(agreement_f1=f1, comparison="ASSERTED_FACTS_BEFORE_ADJUDICATION",
                          annotation_sha256=hashes,
                          agreement_status="PASS" if f1 is not None and f1 >= 0.70 else "STOP")
    except (OSError, ValueError, RebuildBlocked) as error:
        parser.exit(2, f"X1 stopped: {error}\n")
    print(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2))
    return 2 if report.get("agreement_status") == "STOP" else 0


if __name__ == "__main__":
    raise SystemExit(main())
