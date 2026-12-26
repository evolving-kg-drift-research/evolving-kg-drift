from __future__ import annotations

from decimal import Decimal
import json

import pytest

from kg_pipeline.hashing import sha256_file
from kg_pipeline.rebuild_artifacts import RebuildBlocked
from kg_pipeline.x1_capture import capture, verified_body
from kg_pipeline.x1_scoring import read_gold, score


def claim(subject="Acme", relation="partners_with", object_="Beta", evidence="Acme met Beta."):
    return {
        "subject_mention": subject, "relation_name": relation, "object_mention": object_,
        "evidence_text": evidence, "evidence_span_start": 99, "evidence_span_end": 99,
        "is_negative": False, "is_speculative": False,
        "valid_from_extracted": None, "valid_to_extracted": None,
    }


def response(*claims, finish="STOP"):
    return {
        "modelVersion": "gemini-3.8-flash",
        "candidates": [{"finishReason": finish, "content": {"parts": [{"text": json.dumps({"claims": claims})}]}}],
    }


def test_sample_hash_and_scope(tmp_path):
    body = tmp_path / "dev" / "D01.txt"
    body.parent.mkdir()
    body.write_text("locked text", encoding="utf-8")
    row = {"file": "dev/D01.txt", "text_sha256": sha256_file(body)}
    assert verified_body(tmp_path, "dev", row) == "locked text"
    with pytest.raises(RebuildBlocked, match="SCOPE"):
        verified_body(tmp_path, "dev", {**row, "file": "gold/G01.txt"})
    body.write_text("changed", encoding="utf-8")
    with pytest.raises(RebuildBlocked, match="HASH"):
        verified_body(tmp_path, "dev", row)


def test_retries_then_recomputes_spans_and_replays(tmp_path):
    calls = []

    def send(payload):
        calls.append(payload)
        if len(calls) == 1:
            return 200, response(finish="MAX_TOKENS")
        return 200, response(claim(), claim(evidence="Unavailable"))

    args = (tmp_path, "dev/D01", {"request": "fixture"}, "Intro. Acme met Beta.", ["partners_with"])
    first = capture(*args, transport=send, reserve=lambda _: Decimal("0.04"), sleep=lambda _: None)
    assert len(calls) == 2
    verified, missing = first["claims"]
    assert (verified["evidence_span_start"], verified["evidence_span_end"]) == (7, 21)
    assert missing["span_status"] == "SPAN_UNVERIFIED"
    assert capture(*args, transport=send, reserve=lambda _: Decimal("0.04")) == first
    assert len(calls) == 2
    repeat = (tmp_path, "dev/D01/repeat-1", *args[2:])
    capture(*repeat, transport=send, reserve=lambda _: Decimal("0.04"))
    assert len(calls) == 3
    assert len(list((tmp_path / "attempts").glob("*/reservation.json"))) == 3


def test_budget_reserves_before_retry_and_carries_across_requests(tmp_path):
    calls = []

    def send(payload):
        calls.append(payload)
        return 429, {}

    with pytest.raises(RebuildBlocked, match="X1_BUDGET_EXHAUSTED"):
        capture(tmp_path, "dev/D01", {}, "body", ["partners_with"], transport=send,
                reserve=lambda _: Decimal("6.00"), sleep=lambda _: None)
    with pytest.raises(RebuildBlocked, match="X1_BUDGET_EXHAUSTED"):
        capture(tmp_path, "dev/D02", {}, "body", ["partners_with"], transport=send,
                reserve=lambda _: Decimal("5.00"))
    assert len(calls) == 1


def test_malformed_json_does_not_retry(tmp_path):
    invalid = response(claim())
    invalid["candidates"][0]["content"]["parts"] = [{"text": '{"claims":'}]
    calls = []

    def send(payload):
        calls.append(payload)
        return 200, invalid

    with pytest.raises(RebuildBlocked, match="MALFORMED_JSON"):
        capture(tmp_path, "dev/D01", {}, "body", ["partners_with"],
                transport=send, reserve=lambda _: Decimal("0.04"))
    assert len(calls) == 1


def test_replay_checks_original_provider_result_hash(tmp_path):
    args = (tmp_path, "dev/D01", {}, "body", ["partners_with"])
    capture(*args, transport=lambda _: (200, response()), reserve=lambda _: Decimal("0.04"))
    attempt_result = next((tmp_path / "attempts").glob("*/result.json"))
    attempt_result.write_text("{}", encoding="utf-8")
    with pytest.raises(RebuildBlocked, match="X1_ATTEMPT_RESULT_HASH_MISMATCH"):
        capture(*args, transport=lambda _: pytest.fail("replay must not send"), reserve=lambda _: Decimal("0.04"))


def test_scorer_counts_duplicates_and_keeps_unverified_claims():
    gold = {"article": [claim(relation="released_by"), claim()], "empty": []}
    predictions = {"article": [{**claim(subject="Beta", object_="Acme"), "span_status": "SPAN_UNVERIFIED"}, claim(),
                               claim(subject="Beta", relation="released_by", object_="Acme")], "empty": []}
    result = score(gold, predictions)
    assert (result["tp"], result["fp"], result["fn"]) == (1, 2, 1)
    assert result["precision"] == pytest.approx(1 / 3)
    assert result["recall"] == pytest.approx(1 / 2)


def test_empty_population_has_no_score_or_bootstrap_precision():
    result = score({"a": []}, {"a": []})
    assert result["f1"] is None
    assert result["bootstrap_95"]["precision"] == {"interval": None, "defined_resamples": 0}


def test_gold_requires_explicit_no_fact(tmp_path):
    path = tmp_path / "gold.csv"
    headers = "article_id,subject,relation,object,evidence_text,is_speculative,is_negative,note\n"
    path.write_text(headers + "a,,,,,,,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="NO_FACT"):
        read_gold(path, {"a"}, {"partners_with"})
    path.write_text(headers + "a,,,,,,,NO_FACT\n", encoding="utf-8")
    assert read_gold(path, {"a"}, {"partners_with"}) == {"a": []}


def test_locked_gold_adjudicated_matches_contract_and_hash(monkeypatch):
    from pathlib import Path
    import json
    import yaml

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    sample_dir = root / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0"
    adjudicated = sample_dir / "gold_adjudicated.csv"
    if not adjudicated.exists():
        pytest.skip("gold_adjudicated.csv not generated yet")
    manifest = json.loads((sample_dir / "sample_manifest.json").read_text(encoding="utf-8"))
    ontology = yaml.safe_load(x1_run_pilot.ONTOLOGY.read_text(encoding="utf-8"))
    assert ontology["ontology_version"] == "1.1"
    bodies = {row["item_id"]: verified_body(sample_dir, "gold", row) for row in manifest["gold"]}
    gold = read_gold(adjudicated, set(bodies), set(ontology["relations"]), bodies=bodies)
    assert len(gold) == 50
    assert sha256_file(adjudicated) == "b29f522b47f72df9ddca4ad2d76de4a4285c17ac067714961057c53a45471aef"
    self_score = score(gold, gold)
    assert self_score["f1"] == 1.0
    assert self_score["articles"] == 50


def _require_real_x1_sample(sample_dir) -> None:
    """Skip real-sample verification ONLY when the out-of-Git X1 sample directory is absent.

    If the directory exists (even empty, partial, or missing run_manifest.json), do NOT skip so
    incomplete or corrupted local artifacts fail loudly.
    """
    if not sample_dir.exists():
        pytest.skip("Out-of-Git X1 locked sample directory is absent (tracked-only checkout).")


def _build_minimal_x1_sample_fixture(tmp_path, monkeypatch, x1_run_pilot):
    from kg_pipeline.hashing import sha256_text

    sample_dir = tmp_path / "x1_sample"
    (sample_dir / "dev").mkdir(parents=True)
    (sample_dir / "gold").mkdir(parents=True)

    dev_rows = []
    for idx in range(1, 11):
        rel = f"dev/D{idx:02}.txt"
        body = f"dev article {idx}"
        (sample_dir / rel).write_text(body, encoding="utf-8")
        dev_rows.append({
            "item_id": f"D{idx:02}",
            "file": rel,
            "source": "vnexpress" if idx <= 8 else "tuoitre",
            "chars": len(body),
            "text_sha256": sha256_text(body),
            "published_at": "2025-05-01T00:00:00+07:00",
        })

    gold_rows = []
    for idx in range(1, 51):
        rel = f"gold/G{idx:02}.txt"
        body = f"gold article {idx}"
        (sample_dir / rel).write_text(body, encoding="utf-8")
        gold_rows.append({
            "item_id": f"G{idx:02}",
            "file": rel,
            "source": "vnexpress" if idx <= 40 else "tuoitre",
            "chars": len(body),
            "text_sha256": sha256_text(body),
            "published_at": "2025-05-02T00:00:00+07:00" if idx != 50 else None,
        })

    config_sha = x1_run_pilot.LOCKED_FILES[x1_run_pilot.CONFIG]
    (sample_dir / "sample_manifest.json").write_text(
        json.dumps({"config_sha256": config_sha, "dev": dev_rows, "gold": gold_rows}),
        encoding="utf-8",
    )
    (sample_dir / "frame_report.json").write_text("{}", encoding="utf-8")
    (sample_dir / "gold_template.csv").write_text("article_id\n", encoding="utf-8")

    outputs = {
        path.relative_to(sample_dir).as_posix(): sha256_file(path)
        for path in sorted(sample_dir.rglob("*"))
        if path.is_file()
    }
    run_manifest = sample_dir / "run_manifest.json"
    run_manifest.write_text(
        json.dumps({"config_hash": config_sha, "outputs": outputs}),
        encoding="utf-8",
    )
    patched_locked = {
        (run_manifest if path == x1_run_pilot.SAMPLE / "run_manifest.json" else path): (
            sha256_file(run_manifest) if path == x1_run_pilot.SAMPLE / "run_manifest.json" else expected
        )
        for path, expected in x1_run_pilot.LOCKED_FILES.items()
    }
    monkeypatch.setattr(x1_run_pilot, "SAMPLE", sample_dir)
    monkeypatch.setattr(x1_run_pilot, "LOCKED_FILES", patched_locked)
    return sample_dir


def test_x1_verify_sample_uses_locked_v1_1_when_default_ontology_is_v2(monkeypatch) -> None:
    from pathlib import Path
    import yaml

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    default_ontology = root / "config/ontology.yaml"
    assert yaml.safe_load(default_ontology.read_text(encoding="utf-8"))["ontology_version"] == "2.0"
    assert yaml.safe_load(x1_run_pilot.ONTOLOGY.read_text(encoding="utf-8"))["ontology_version"] == "1.1"
    assert x1_run_pilot.ONTOLOGY == root / "config/ontology_v1_1.yaml"
    assert sha256_file(default_ontology) != x1_run_pilot.LOCKED_FILES[x1_run_pilot.ONTOLOGY]

    _require_real_x1_sample(x1_run_pilot.SAMPLE)
    _, report = x1_run_pilot.verify_sample()
    assert report["verified_files"] == 63
    assert report["gold"] == 50
    assert report["dev"] == 10


def test_x1_verify_sample_fixture_verifies_63_files_and_rejects_tampering(tmp_path, monkeypatch) -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    sample_dir = _build_minimal_x1_sample_fixture(tmp_path, monkeypatch, x1_run_pilot)
    _, report = x1_run_pilot.verify_sample()
    assert report["verified_files"] == 63
    assert report["gold"] == 50
    assert report["dev"] == 10
    assert report["gold_missing_published_at"] == {"tuoitre": 1}

    target = sample_dir / "gold/G01.txt"
    original = target.read_bytes()
    target.write_bytes(original + b"!")
    with pytest.raises(RebuildBlocked, match=r"X1 sample file mismatch: gold/G01\.txt"):
        x1_run_pilot.verify_sample()
    target.write_bytes(original)

    extra = sample_dir / "gold/extra.txt"
    extra.write_text("x", encoding="utf-8")
    run_manifest = sample_dir / "run_manifest.json"
    manifest_data = json.loads(run_manifest.read_text(encoding="utf-8"))
    manifest_data["outputs"]["gold/extra.txt"] = sha256_file(extra)
    run_manifest.write_text(json.dumps(manifest_data), encoding="utf-8")
    monkeypatch.setitem(x1_run_pilot.LOCKED_FILES, run_manifest, sha256_file(run_manifest))
    with pytest.raises(RebuildBlocked, match="X1 sample file inventory changed"):
        x1_run_pilot.verify_sample()


def test_x1_real_sample_guard_skips_only_when_absent(tmp_path) -> None:
    absent = tmp_path / "missing_x1_sample"
    with pytest.raises(pytest.skip.Exception, match="tracked-only checkout"):
        _require_real_x1_sample(absent)

    absent.mkdir()
    _require_real_x1_sample(absent)  # Empty / partial dir must NOT skip.


def test_x1_verify_sample_rejects_one_byte_modified_v1_1_copy(tmp_path, monkeypatch) -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    raw = bytearray((root / "config/ontology_v1_1.yaml").read_bytes())
    raw[-1] ^= 0x01
    tampered = tmp_path / "ontology_v1_1.yaml"
    tampered.write_bytes(bytes(raw))

    patched_locked = {
        (tampered if path == x1_run_pilot.ONTOLOGY else path): expected
        for path, expected in x1_run_pilot.LOCKED_FILES.items()
    }
    monkeypatch.setattr(x1_run_pilot, "LOCKED_FILES", patched_locked)

    with pytest.raises(RebuildBlocked, match=r"X1 lock mismatch: ontology_v1_1\.yaml"):
        x1_run_pilot.verify_sample()


def _build_gold_fixture(tmp_path):
    from kg_pipeline.hashing import sha256_json, sha256_text
    from kg_pipeline.x1_gold import evaluate_go_no_go, run_gold_evaluation  # noqa: F401

    sample_dir = tmp_path / "sample"
    (sample_dir / "gold").mkdir(parents=True)
    run_dir = tmp_path / "run"

    articles = [
        (
            "g1",
            "gold/G01.txt",
            "vnexpress",
            [
                ("Alpha Labs", "partners_with", "Beta Corp", "Alpha Labs met Beta Corp."),
                ("Alpha Labs", "released_by", "Model One", "Model One was built by Alpha Labs."),
                ("Gamma Inc", "invested_in", "Delta AI", "Gamma Inc backed Delta AI."),
            ],
        ),
        (
            "g2",
            "gold/G02.txt",
            "vnexpress",
            [
                ("Epsilon Co", "partners_with", "Zeta Labs", "Epsilon Co signed with Zeta Labs."),
                ("Eta Soft", "released_by", "Tool X", "Tool X came from Eta Soft."),
                ("Theta Corp", "invested_in", "Iota Labs", "Theta Corp funded Iota Labs."),
            ],
        ),
        (
            "g3",
            "gold/G03.txt",
            "tuoitre",
            [
                ("Kappa AI", "partners_with", "Lambda Org", "Kappa AI joined Lambda Org."),
                ("Mu Labs", "released_by", "Bot Nine", "Bot Nine was launched by Mu Labs."),
                ("Nu Group", "invested_in", "Xi Tech", "Nu Group invested in Xi Tech."),
            ],
        ),
    ]

    rows = []
    csv_lines = ["article_id,subject,relation,object,evidence_text,is_speculative,is_negative,note\n"]
    responses_by_text = {}
    for item_id, rel_path, source, facts in articles:
        text = " ".join(ev for _, _, _, ev in facts)
        (sample_dir / rel_path).write_text(text, encoding="utf-8")
        rows.append({
            "item_id": item_id,
            "file": rel_path,
            "source": source,
            "text_sha256": sha256_text(text),
        })
        for subj, rel, obj, ev in facts:
            csv_lines.append(f"{item_id},{subj},{rel},{obj},{ev},false,false,\n")
        responses_by_text[text] = [claim(subject=s, relation=r, object_=o, evidence=ev) for s, r, o, ev in facts]

    gold_csv = sample_dir / "gold_adjudicated.csv"
    gold_csv.write_text("".join(csv_lines), encoding="utf-8")
    prompt_file = tmp_path / "prompt_v3.txt"
    prompt_file.write_bytes(b"Relations: {relations}\n{text}")
    ontology_file = tmp_path / "ontology_v1_1.yaml"
    ontology_file.write_text("ontology_version: '1.1'\nrelations:\n  partners_with: {}\n", encoding="utf-8")

    locked_files = {
        gold_csv: sha256_file(gold_csv),
        prompt_file: sha256_file(prompt_file),
        ontology_file: sha256_file(ontology_file),
    }
    extractor_config = {
        "model": "gemini-3.1-flash-lite",
        "api_version": "v1beta",
        "phase": "pilot",
        "payload_policy": "approved_public_clean_text_only",
        "temperature": 0,
        "max_input_chars": 30_000,
        "max_output_tokens": 8192,
        "prompt_template": prompt_file.read_bytes().decode("utf-8"),
    }
    relations = ["partners_with", "released_by", "invested_in"]

    def make_ok_response(payload):
        prompt_text = payload["contents"][0]["parts"][0]["text"]
        for article_text, claims_list in responses_by_text.items():
            if article_text in prompt_text:
                return 200, {
                    "modelVersion": "gemini-3.1-flash-lite",
                    "candidates": [
                        {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps({"claims": claims_list})}]}}
                    ],
                }
        raise AssertionError("Unexpected article payload")

    return {
        "run_dir": run_dir,
        "sample_dir": sample_dir,
        "gold_rows": rows,
        "gold_csv": gold_csv,
        "prompt_file": prompt_file,
        "ontology_file": ontology_file,
        "locked_files": locked_files,
        "extractor_config": extractor_config,
        "relations": relations,
        "resolved_config_sha256": sha256_json({**extractor_config, "relations": relations}),
        "make_ok_response": make_ok_response,
    }


def test_gold_fixture_stops_on_lock_mismatch(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    raw = bytearray(fx["prompt_file"].read_bytes())
    raw[-1] ^= 0x01
    fx["prompt_file"].write_bytes(bytes(raw))

    calls = []

    def send(payload):
        calls.append(payload)
        return fx["make_ok_response"](payload)

    with pytest.raises(RebuildBlocked, match=r"X1_GOLD_LOCK_MISMATCH: prompt_v3\.txt"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send,
            reserve=lambda _: Decimal("0.041"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert calls == []


def test_gold_fixture_counts_retries_against_pilot_10_usd_cap(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    calls = []

    def send_503(payload):
        calls.append(payload)
        return 503, {}

    with pytest.raises(RebuildBlocked, match="X1_BUDGET_EXHAUSTED"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send_503,
            reserve=lambda _: Decimal("0.041"),
            prior_external_reserved_usd=Decimal("9.90"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert len(calls) == 2
    reservations = list((fx["run_dir"] / "attempts").glob("*/reservation.json"))
    assert len(reservations) == 2
    total_reserved = Decimal("9.90") + sum(
        Decimal(json.loads(p.read_text(encoding="utf-8"))["reserved_usd"]) for p in reservations
    )
    assert total_reserved == Decimal("9.982")
    assert total_reserved <= Decimal("10.00")


def test_gold_fixture_resumes_from_cache_and_rescores_identically(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    calls = []

    def send(payload):
        calls.append(payload)
        return fx["make_ok_response"](payload)

    reserve_count = 0

    def interrupt_on_second(_payload):
        nonlocal reserve_count
        reserve_count += 1
        if reserve_count == 2:
            raise RebuildBlocked("SIMULATED_INTERRUPTION")
        return Decimal("0.041")

    with pytest.raises(RebuildBlocked, match="SIMULATED_INTERRUPTION"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send,
            reserve=interrupt_on_second,
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert len(calls) == 1

    resumed = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        transport=send,
        reserve=lambda _: Decimal("0.041"),
        prior_external_reserved_usd=Decimal("2.073896"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert len(calls) == 3
    assert resumed["go_no_go"]["decision"] == "GO"
    assert resumed["terminal_failure_articles"] == 0
    assert resumed["metrics"]["articles"] == 3

    replayed = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        transport=lambda _: pytest.fail("cache replay must not invoke transport"),
        reserve=lambda _: pytest.fail("cache replay must not reserve"),
        prior_external_reserved_usd=Decimal("2.073896"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert replayed == resumed


def test_gold_fixture_counts_terminal_failure_in_six_go_no_go_criteria(tmp_path) -> None:
    from kg_pipeline.x1_gold import evaluate_go_no_go, run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    calls = []

    def send_with_g3_failure(payload):
        calls.append(payload)
        text = payload["contents"][0]["parts"][0]["text"]
        if "Kappa AI joined Lambda Org." in text:
            return 503, {}
        return fx["make_ok_response"](payload)

    report = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        transport=send_with_g3_failure,
        reserve=lambda _: Decimal("0.041"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert len(calls) == 5
    assert report["metrics"]["articles"] == 3
    assert report["metrics"]["tp"] == 6
    assert report["metrics"]["fn"] == 3
    assert report["metrics"]["recall"] == pytest.approx(2 / 3)
    assert report["terminal_failure_articles"] == 1
    assert [row["status"] for row in report["per_article"]] == ["OK", "OK", "X1_RETRY_LIMIT"]

    expected_criteria = {
        "precision_point",
        "precision_ci_lower",
        "recall_point",
        "correct_asserted_facts_per_article",
        "terminal_failure_articles",
        "span_verified_rate",
    }
    assert set(report["go_no_go"]["criteria"]) == expected_criteria
    assert report["go_no_go"]["decision"] == "NO-GO"
    assert report["go_no_go"]["criteria"]["correct_asserted_facts_per_article"]["passed"] is False
    assert report["go_no_go"]["criteria"]["terminal_failure_articles"]["value"] == 1

    replayed = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        transport=lambda _: pytest.fail("cache replay must not invoke transport"),
        reserve=lambda _: pytest.fail("cache replay must not reserve"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert replayed == report

    passing_metrics = {
        "precision": 0.90,
        "recall": 0.80,
        "correct_asserted_facts_per_article": 3.0,
        "span_verified_rate": 0.98,
        "bootstrap_95": {"precision": {"interval": [0.80, 0.96], "defined_resamples": 10000}},
    }
    exceeded = evaluate_go_no_go(passing_metrics, terminal_failure_articles=3)
    assert exceeded["decision"] == "NO-GO"
    assert exceeded["criteria"]["terminal_failure_articles"]["passed"] is False


def test_gold_fixture_rejects_in_memory_prompt_mutation(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    mutated_config = {**fx["extractor_config"], "prompt_template": "TAMPERED {relations}\n{text}"}
    calls = []

    def send(payload):
        calls.append(payload)
        return fx["make_ok_response"](payload)

    with pytest.raises(RebuildBlocked, match="X1_GOLD_PROMPT_MISMATCH"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            mutated_config,
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send,
            reserve=lambda _: Decimal("0.041"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert calls == []


def test_gold_fixture_enforces_budget_on_cache_replay_and_joint_attempt_cap(tmp_path) -> None:
    from kg_pipeline.storage import write_json_immutable
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    report = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        transport=fx["make_ok_response"],
        reserve=lambda _: Decimal("0.041"),
        prior_external_reserved_usd=Decimal("2.073896"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert report["total_reserved_usd"] == "2.196896"

    with pytest.raises(RebuildBlocked, match="X1_BUDGET_EXHAUSTED"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=lambda _: pytest.fail("cache replay must not invoke transport"),
            reserve=lambda _: pytest.fail("cache replay must not reserve"),
            prior_external_reserved_usd=Decimal("9.99"),
            expected_model_version="gemini-3.1-flash-lite",
        )

    capped_run = tmp_path / "capped_run"
    for idx in range(33):
        attempt = capped_run / "attempts" / f"dev_seed_{idx:02d}_1"
        write_json_immutable(attempt / "reservation.json", {
            "request_key": f"dev_{idx}",
            "reserved_usd": "0.041",
        })
        write_json_immutable(attempt / "result.json", {"model_version": "gemini-3.1-flash-lite"})

    # 33 dev attempts + 147 max primary attempts = 180 ceiling, leaving 10 slots reserved for repeats under cap 190.
    calls = []

    def send_fail(payload):
        calls.append(payload)
        return 503, {}

    with pytest.raises(RebuildBlocked, match="X1_BUDGET_EXHAUSTED"):
        run_gold_evaluation(
            capped_run,
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send_fail,
            reserve=lambda _: Decimal("0.041"),
            max_attempts=35,
            repeat_attempts_reserved=1,
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert len(calls) == 1


@pytest.mark.parametrize("status_code", [401, 403])
def test_gold_fixture_aborts_immediately_on_auth_errors(tmp_path, status_code: int) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    calls = []

    def send_auth_fail(payload):
        calls.append(payload)
        return status_code, {}

    with pytest.raises(RebuildBlocked, match=f"X1_HTTP_{status_code}"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send_auth_fail,
            reserve=lambda _: Decimal("0.041"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert len(calls) == 1
    assert not (fx["run_dir"] / "terminal_failures").exists()


def test_gold_fixture_interrupted_attempt_without_result_stops_with_zero_calls(tmp_path) -> None:
    from kg_pipeline.storage import write_json_immutable
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    orphaned = fx["run_dir"] / "attempts" / "orphaned_attempt_1"
    write_json_immutable(orphaned / "reservation.json", {
        "request_key": "orphaned_attempt",
        "reserved_usd": "0.041",
    })
    calls = []

    def send(payload):
        calls.append(payload)
        return fx["make_ok_response"](payload)

    with pytest.raises(RebuildBlocked, match="X1_INTERRUPTED_ATTEMPT_REQUIRES_REVIEW"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send,
            reserve=lambda _: Decimal("0.041"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert calls == []


def test_gold_fixture_computes_determinism_jaccard_and_v1_local_baseline(tmp_path) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    claims_parquet = tmp_path / "extracted_claims.parquet"
    pq.write_table(
        pa.table({
            "source_id": ["g1", "g1"],
            "subject_mention": ["Alpha Labs", "Wrong Subject"],
            "relation_name": ["partners_with", "partners_with"],
            "object_mention": ["Beta Corp", "Wrong Object"],
            "is_negative": [False, False],
            "is_speculative": [False, False],
        }),
        claims_parquet,
    )

    def send_with_repeat_drift(payload):
        status, body = fx["make_ok_response"](payload)
        text = payload["contents"][0]["parts"][0]["text"]
        if "Epsilon Co signed with Zeta Labs." in text:
            if getattr(send_with_repeat_drift, "seen_g2", False):
                parsed = json.loads(body["candidates"][0]["content"]["parts"][0]["text"])
                parsed["claims"] = parsed["claims"][:1]
                body["candidates"][0]["content"]["parts"][0]["text"] = json.dumps(parsed)
            send_with_repeat_drift.seen_g2 = True
        return status, body

    report = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        repeat_rows=fx["gold_rows"][:2],
        v1_local_claims_parquet=claims_parquet,
        transport=send_with_repeat_drift,
        reserve=lambda _: Decimal("0.041"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert report["determinism"]["articles"] == 2
    assert report["determinism"]["valid_pairs"] == 2
    assert report["determinism"]["failed_pairs"] == 0
    assert report["determinism"]["per_article"]["g1"] == 1.0
    assert report["determinism"]["per_article"]["g2"] == pytest.approx(1 / 3)
    assert report["determinism"]["mean_jaccard"] == pytest.approx(2 / 3)
    assert report["budget"]["primary_max_attempts_ceiling"] == 188
    assert report["budget"]["attempts_count"] == 5
    assert report["v1_local_baseline"]["articles"] == 2
    assert report["v1_local_baseline"]["tp"] == 1
    assert report["v1_local_baseline"]["fp"] == 1
    assert report["v1_local_baseline"]["fn"] == 5


def test_v1_local_baseline_on_locked_40_vnexpress_gold_articles(monkeypatch) -> None:
    from pathlib import Path
    import yaml

    from kg_pipeline.x1_gold import score_v1_local_baseline

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    adjudicated = x1_run_pilot.SAMPLE / "gold_adjudicated.csv"
    claims_parquet = x1_run_pilot.V1_LOCAL_CLAIMS
    if not adjudicated.exists() or not claims_parquet.exists():
        pytest.skip("gold_adjudicated.csv or v3_1 extracted_claims.parquet not present")
    manifest = json.loads((x1_run_pilot.SAMPLE / "sample_manifest.json").read_text(encoding="utf-8"))
    ontology = yaml.safe_load(x1_run_pilot.ONTOLOGY.read_text(encoding="utf-8"))
    bodies = {row["item_id"]: verified_body(x1_run_pilot.SAMPLE, "gold", row) for row in manifest["gold"]}
    gold = read_gold(adjudicated, set(bodies), set(ontology["relations"]), bodies=bodies)
    vne_ids = {row["item_id"] for row in manifest["gold"] if row["source"] == "vnexpress"}
    assert len(vne_ids) == 40
    baseline = score_v1_local_baseline(gold, claims_parquet, vne_ids)
    assert baseline["articles"] == 40
    assert set(baseline["by_source"]) == {"vnexpress"}
    assert baseline["tp"] + baseline["fp"] > 0


def test_fixture_gold_cli_offline(tmp_path, monkeypatch, capsys) -> None:
    from pathlib import Path
    import sys

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    if not (x1_run_pilot.SAMPLE / "gold_adjudicated.csv").is_file() or not x1_run_pilot.DEFAULT_PROMPT.is_file():
        pytest.skip("locked Gold CSV or Dev v3 prompt not present")

    monkeypatch.setattr(x1_run_pilot, "PILOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["x1_run_pilot.py", "fixture-gold", "--run-id", "fixture_gold_1"])
    assert x1_run_pilot.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "OFFLINE_GOLD_FIXTURE"
    assert payload["requests_sent_to_provider"] == 0
    assert payload["gold_result"]["metrics"]["articles"] == 50
    assert payload["gold_result"]["determinism"]["articles"] == 10
    assert payload["gold_result"]["v1_local_baseline"]["articles"] == 40
    assert (tmp_path / "fixture_gold_1" / "run_manifest.json").is_file()


def test_gold_fixture_rejects_in_memory_max_output_tokens_mutation(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    mutated_config = {**fx["extractor_config"], "max_output_tokens": 4096}
    calls = []

    def send(payload):
        calls.append(payload)
        return fx["make_ok_response"](payload)

    with pytest.raises(RebuildBlocked, match="X1_GOLD_CONFIG_HASH_MISMATCH"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            mutated_config,
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            transport=send,
            reserve=lambda _: Decimal("0.041"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert calls == []


def test_gold_fixture_repeat_uses_single_attempt_and_preserves_next_slot(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    repeat_calls_g1 = 0

    def send_repeat_g1_503(payload):
        nonlocal repeat_calls_g1
        text = payload["contents"][0]["parts"][0]["text"]
        if "Alpha Labs met Beta Corp." in text:
            repeat_calls_g1 += 1
            if repeat_calls_g1 == 2:
                return 503, {}
        return fx["make_ok_response"](payload)

    report = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        repeat_rows=fx["gold_rows"][:2],
        max_attempts=5,
        repeat_attempts_reserved=2,
        transport=send_repeat_g1_503,
        reserve=lambda _: Decimal("0.041"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert repeat_calls_g1 == 2
    assert report["budget"]["attempts_count"] == 5
    assert report["determinism"]["articles"] == 2
    assert report["determinism"]["valid_pairs"] == 1
    assert report["determinism"]["failed_pairs"] == 1
    assert report["determinism"]["failed_pair_details"] == {
        "g1": {"primary_status": "OK", "repeat_status": "X1_RETRY_LIMIT"},
    }
    assert report["determinism"]["mean_jaccard"] == 1.0


def test_gold_fixture_jaccard_excludes_both_failed_pairs(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)

    def send_g1_always_503(payload):
        text = payload["contents"][0]["parts"][0]["text"]
        if "Alpha Labs met Beta Corp." in text:
            return 503, {}
        return fx["make_ok_response"](payload)

    report = run_gold_evaluation(
        fx["run_dir"],
        fx["sample_dir"],
        fx["gold_rows"],
        fx["gold_csv"],
        fx["relations"],
        fx["extractor_config"],
        fx["locked_files"],
        prompt_path=fx["prompt_file"],
        expected_resolved_config_sha256=fx["resolved_config_sha256"],
        repeat_rows=fx["gold_rows"][:1],
        transport=send_g1_always_503,
        reserve=lambda _: Decimal("0.041"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert report["determinism"]["articles"] == 1
    assert report["determinism"]["valid_pairs"] == 0
    assert report["determinism"]["failed_pairs"] == 1
    assert report["determinism"]["failed_pair_details"] == {
        "g1": {"primary_status": "X1_RETRY_LIMIT", "repeat_status": "X1_RETRY_LIMIT"},
    }
    assert report["determinism"]["mean_jaccard"] is None


def test_gold_preflight_reads_manifest_bound_33_dev_ledger_read_only(tmp_path, monkeypatch, capsys) -> None:
    from pathlib import Path
    import sys

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    live_dir = x1_run_pilot.PILOT / f"live_{x1_run_pilot.SAMPLE.name}"
    if not (live_dir / "experiment_manifest.json").is_file():
        pytest.skip("live dev pilot manifest not present")

    monkeypatch.setattr(sys, "argv", ["x1_run_pilot.py", "gold-preflight"])
    # The live ledger can contain subsequent Gold attempts. A Dev-only preflight must reject them.
    manifest_path = live_dir / "experiment_manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    hashes = manifest["artifacts"]["hashes"]
    bound = {name for name in hashes if name.startswith("attempts/")}
    live = {p.relative_to(live_dir).as_posix() for p in live_dir.glob("attempts/*/reservation.json")}
    if live - bound:
        with pytest.raises(SystemExit) as stopped:
            x1_run_pilot.main()
        assert stopped.value.code == 2
        assert "X1_GOLD_LEDGER_MANIFEST_MISMATCH" in capsys.readouterr().err
    # Replay the original manifest and its exact attempt files off-line, without editing history.
    replay = tmp_path / live_dir.name
    for name in sorted(bound | {"experiment_manifest.json", "model_probe_31/report.json"}):
        target = replay / name
        assert target.resolve().is_relative_to(replay.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((live_dir / name).read_bytes())
        if name in hashes:
            assert sha256_file(target) == hashes[name]
    monkeypatch.setattr(x1_run_pilot, "PILOT", tmp_path)
    assert x1_run_pilot.main() == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "OFFLINE_GOLD_PREFLIGHT"
    assert payload["requests_sent_to_provider"] == 0
    pf = payload["gold_preflight"]
    assert pf["existing_attempts"] == 33
    assert pf["repeat_attempts_reserved"] == 10
    assert pf["primary_max_attempts_ceiling"] == 180
    assert pf["remaining_primary_attempts"] == 147
    assert pf["total_prior_reserved_usd"] == "2.073896"
    assert pf["gold_payloads_verified"] == 50
    assert pf["formal_freeze"] is False
    assert pf["status"] == "PREFLIGHT_PASS_HOLD_FORMAL_FREEZE_FALSE"


def _seed_temp_pilot_for_preflight(tmp_path, monkeypatch):
    from pathlib import Path
    import sys

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot
    from kg_pipeline.storage import write_json_immutable

    if not (x1_run_pilot.SAMPLE / "gold_adjudicated.csv").is_file() or not x1_run_pilot.DEFAULT_PROMPT.is_file():
        pytest.skip("locked Gold CSV or Dev v3 prompt not present")

    live_src = x1_run_pilot.PILOT / f"live_{x1_run_pilot.SAMPLE.name}"
    live_dst = tmp_path / "live_pilot"
    probe_dst = live_dst / "model_probe_31" / "report.json"
    probe_dst.parent.mkdir(parents=True)
    probe_dst.write_bytes((live_src / "model_probe_31" / "report.json").read_bytes())

    artifact_hashes = {}
    for idx in range(33):
        rel_res = f"attempts/dev_{idx:02d}_1/reservation.json"
        rel_out = f"attempts/dev_{idx:02d}_1/result.json"
        write_json_immutable(live_dst / rel_res, {"request_key": f"dev_{idx}", "reserved_usd": "0.041"})
        write_json_immutable(live_dst / rel_out, {"model_version": "gemini-3.1-flash-lite"})
        artifact_hashes[rel_res] = sha256_file(live_dst / rel_res)
        artifact_hashes[rel_out] = sha256_file(live_dst / rel_out)

    manifest = json.loads((live_src / "experiment_manifest.json").read_text(encoding="utf-8"))
    manifest["artifacts"] = {"hashes": artifact_hashes}
    write_json_immutable(live_dst / "experiment_manifest.json", manifest)
    sample = json.loads((x1_run_pilot.SAMPLE / "sample_manifest.json").read_text(encoding="utf-8"))
    assert sys.version_info >= (3, 10)
    return x1_run_pilot, live_dst, sample, manifest


def test_gold_preflight_rejects_missing_dev_reservation_in_temp_copy(tmp_path, monkeypatch) -> None:
    from kg_pipeline.x1_gold import preflight_gold_from_pilot

    x1_run_pilot, live_dst, sample, _manifest = _seed_temp_pilot_for_preflight(tmp_path, monkeypatch)
    (live_dst / "attempts" / "dev_00_1" / "reservation.json").unlink()

    with pytest.raises(RebuildBlocked, match="X1_GOLD_LEDGER_MANIFEST_MISMATCH"):
        preflight_gold_from_pilot(
            live_run_dir=live_dst,
            sample_dir=x1_run_pilot.SAMPLE,
            gold_rows=sample["gold"],
            base_config_path=x1_run_pilot.CONFIG,
            ontology_path=x1_run_pilot.ONTOLOGY,
            amendment_path=x1_run_pilot.AMENDMENT,
            prompt_path=x1_run_pilot.DEFAULT_PROMPT,
            base_locked_files=x1_run_pilot.LOCKED_FILES,
        )


def test_gold_preflight_rejects_string_formal_freeze(tmp_path, monkeypatch) -> None:
    from kg_pipeline.x1_gold import preflight_gold_from_pilot

    x1_run_pilot, live_dst, sample, manifest = _seed_temp_pilot_for_preflight(tmp_path, monkeypatch)
    manifest["candidate_prompt"]["formal_freeze"] = "false"
    (live_dst / "experiment_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RebuildBlocked, match="X1_GOLD_INVALID_FORMAL_FREEZE_FLAG"):
        preflight_gold_from_pilot(
            live_run_dir=live_dst,
            sample_dir=x1_run_pilot.SAMPLE,
            gold_rows=sample["gold"],
            base_config_path=x1_run_pilot.CONFIG,
            ontology_path=x1_run_pilot.ONTOLOGY,
            amendment_path=x1_run_pilot.AMENDMENT,
            prompt_path=x1_run_pilot.DEFAULT_PROMPT,
            base_locked_files=x1_run_pilot.LOCKED_FILES,
        )


def test_run_gold_cli_blocks_without_formal_freeze_true(tmp_path, monkeypatch, capsys) -> None:
    from pathlib import Path
    import sys

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import scripts.x1_run_pilot as x1_run_pilot

    live_dir = x1_run_pilot.PILOT / f"live_{x1_run_pilot.SAMPLE.name}"
    manifest_path = live_dir / "experiment_manifest.json"
    if not manifest_path.is_file():
        pytest.skip("live dev pilot manifest not present")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    gold_manifest = tmp_path / "gold_freeze_manifest.json"
    gold_manifest.write_text(json.dumps({
        "formal_freeze": False,
        "prompt_sha256": manifest["candidate_prompt"]["sha256"],
        "resolved_config_sha256": manifest["inputs"]["config_hash"],
        "gold_adjudicated_sha256": manifest["inputs"]["gold_lock_sha256"],
        "amendment_sha256": manifest["inputs"]["amendment_sha256"],
        "base_experiment_manifest_sha256": sha256_file(manifest_path),
    }), encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["x1_run_pilot.py", "run-gold", "--gold-manifest", str(gold_manifest)])
    with pytest.raises(SystemExit) as exc_info:
        x1_run_pilot.main()
    assert exc_info.value.code == 2
    assert "X1_GOLD_FORMAL_FREEZE_REQUIRED" in capsys.readouterr().err


def test_run_gold_cli_requires_gold_manifest_even_if_dev_manifest_is_true(tmp_path, monkeypatch) -> None:
    x1_run_pilot, live_dst, _sample, manifest = _seed_temp_pilot_for_preflight(tmp_path, monkeypatch)
    manifest["candidate_prompt"]["formal_freeze"] = True
    (live_dst / "experiment_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    pilot_root = tmp_path / "pilot_root"
    live_dir = pilot_root / f"live_{x1_run_pilot.SAMPLE.name}"
    live_dir.parent.mkdir(parents=True)
    live_dst.rename(live_dir)
    monkeypatch.setattr(x1_run_pilot, "PILOT", pilot_root)
    monkeypatch.setenv("GEMINI_API_KEY", "unused-dummy-key")
    monkeypatch.setattr("sys.argv", ["x1_run_pilot.py", "run-gold"])
    with pytest.raises(SystemExit) as exc_info:
        x1_run_pilot.main()
    assert exc_info.value.code == 2


def test_gold_resume_at_180_allows_10_repeats_from_cached_primary_and_blocks_missing_primary(tmp_path) -> None:
    from kg_pipeline.hashing import sha256_json, sha256_text
    from kg_pipeline.storage import write_json_immutable
    from kg_pipeline.x1_gold import run_gold_evaluation

    sample_dir = tmp_path / "sample50"
    (sample_dir / "gold").mkdir(parents=True)
    run_dir = tmp_path / "cached_50_run"
    rows = []
    csv_lines = ["article_id,subject,relation,object,evidence_text,is_speculative,is_negative,note\n"]
    responses_by_text = {}
    for idx in range(1, 51):
        item_id = f"g{idx:02d}"
        rel_path = f"gold/G{idx:02d}.txt"
        subj = f"Alpha{idx}"
        obj = f"Beta{idx}"
        ev = f"{subj} met {obj}."
        (sample_dir / rel_path).write_text(ev, encoding="utf-8")
        rows.append({
            "item_id": item_id,
            "file": rel_path,
            "source": "vnexpress" if idx <= 40 else "tuoitre",
            "text_sha256": sha256_text(ev),
        })
        csv_lines.append(f"{item_id},{subj},partners_with,{obj},{ev},false,false,\n")
        responses_by_text[ev] = [claim(subject=subj, relation="partners_with", object_=obj, evidence=ev)]

    gold_csv = sample_dir / "gold_adjudicated.csv"
    gold_csv.write_text("".join(csv_lines), encoding="utf-8")
    prompt_file = tmp_path / "prompt_v3.txt"
    prompt_file.write_bytes(b"Relations: {relations}\n{text}")
    ontology_file = tmp_path / "ontology_v1_1.yaml"
    ontology_file.write_text("ontology_version: '1.1'\nrelations:\n  partners_with: {}\n", encoding="utf-8")
    locked_files = {
        gold_csv: sha256_file(gold_csv),
        prompt_file: sha256_file(prompt_file),
        ontology_file: sha256_file(ontology_file),
    }
    relations = ["partners_with"]
    extractor_config = {
        "model": "gemini-3.1-flash-lite",
        "api_version": "v1beta",
        "phase": "pilot",
        "payload_policy": "approved_public_clean_text_only",
        "temperature": 0,
        "max_input_chars": 30_000,
        "max_output_tokens": 8192,
        "prompt_template": prompt_file.read_bytes().decode("utf-8"),
    }
    resolved_sha = sha256_json({**extractor_config, "relations": relations})

    def make_50_ok(payload):
        prompt_text = payload["contents"][0]["parts"][0]["text"]
        for article_text, claims_list in responses_by_text.items():
            if article_text in prompt_text:
                return 200, {
                    "modelVersion": "gemini-3.1-flash-lite",
                    "candidates": [
                        {"finishReason": "STOP", "content": {"parts": [{"text": json.dumps({"claims": claims_list})}]}}
                    ],
                }
        raise AssertionError("Unexpected payload")

    primary_calls = []
    run_gold_evaluation(
        run_dir,
        sample_dir,
        rows,
        gold_csv,
        relations,
        extractor_config,
        locked_files,
        prompt_path=prompt_file,
        expected_resolved_config_sha256=resolved_sha,
        transport=lambda p: (primary_calls.append(p) or make_50_ok(p)),
        reserve=lambda _: Decimal("0.01"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert len(primary_calls) == 50

    # Seed 130 prior dev/retry attempts so total attempts on disk == 180 with all 50 primary results cached.
    for idx in range(130):
        attempt = run_dir / "attempts" / f"prior_seed_{idx:03d}_1"
        write_json_immutable(attempt / "reservation.json", {"request_key": f"prior_{idx}", "reserved_usd": "0.01"})
        write_json_immutable(attempt / "result.json", {"model_version": "gemini-3.1-flash-lite"})

    repeat_calls = []

    def send_repeat(payload):
        repeat_calls.append(payload)
        return make_50_ok(payload)

    resumed = run_gold_evaluation(
        run_dir,
        sample_dir,
        rows,
        gold_csv,
        relations,
        extractor_config,
        locked_files,
        prompt_path=prompt_file,
        expected_resolved_config_sha256=resolved_sha,
        repeat_rows=rows[:10],
        repeat_attempts_reserved=10,
        max_attempts=190,
        transport=send_repeat,
        reserve=lambda _: Decimal("0.01"),
        expected_model_version="gemini-3.1-flash-lite",
    )
    assert len(repeat_calls) == 10
    assert resumed["metrics"]["articles"] == 50
    assert resumed["budget"]["attempts_count"] == 190
    assert resumed["budget"]["remaining_attempts"] == 0
    assert resumed["determinism"]["articles"] == 10
    assert resumed["determinism"]["valid_pairs"] == 10
    assert resumed["determinism"]["mean_jaccard"] == 1.0

    # When 180 attempts are used and a primary article is NOT cached, resume must fail closed without GO/NO-GO.
    fx2 = _build_gold_fixture(tmp_path / "uncached_at_180")
    for idx in range(180):
        attempt = fx2["run_dir"] / "attempts" / f"prior_seed_{idx:03d}_1"
        write_json_immutable(attempt / "reservation.json", {"request_key": f"prior_{idx}", "reserved_usd": "0.01"})
        write_json_immutable(attempt / "result.json", {"model_version": "gemini-3.1-flash-lite"})

    uncached_calls = []

    def send_never(payload):
        uncached_calls.append(payload)
        return fx2["make_ok_response"](payload)

    with pytest.raises(RebuildBlocked, match="X1_BUDGET_EXHAUSTED"):
        run_gold_evaluation(
            fx2["run_dir"],
            fx2["sample_dir"],
            fx2["gold_rows"],
            fx2["gold_csv"],
            fx2["relations"],
            fx2["extractor_config"],
            fx2["locked_files"],
            prompt_path=fx2["prompt_file"],
            expected_resolved_config_sha256=fx2["resolved_config_sha256"],
            repeat_rows=fx2["gold_rows"][:3],
            repeat_attempts_reserved=10,
            max_attempts=190,
            transport=send_never,
            reserve=lambda _: Decimal("0.01"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert uncached_calls == []
    assert not (fx2["run_dir"] / "gold" / "report.json").exists()


def test_gold_fixture_missing_v1_local_baseline_stops_before_first_call(tmp_path) -> None:
    from kg_pipeline.x1_gold import run_gold_evaluation

    fx = _build_gold_fixture(tmp_path)
    missing_parquet = tmp_path / "missing_extracted_claims.parquet"
    calls = []

    def send(payload):
        calls.append(payload)
        return fx["make_ok_response"](payload)

    with pytest.raises(RebuildBlocked, match="X1_GOLD_BASELINE_MISSING"):
        run_gold_evaluation(
            fx["run_dir"],
            fx["sample_dir"],
            fx["gold_rows"],
            fx["gold_csv"],
            fx["relations"],
            fx["extractor_config"],
            fx["locked_files"],
            prompt_path=fx["prompt_file"],
            expected_resolved_config_sha256=fx["resolved_config_sha256"],
            v1_local_claims_parquet=missing_parquet,
            require_v1_local_baseline=True,
            transport=send,
            reserve=lambda _: Decimal("0.041"),
            expected_model_version="gemini-3.1-flash-lite",
        )
    assert calls == []


def test_gold_preflight_allows_resume_at_180_attempts_and_rejects_missing_baseline(tmp_path, monkeypatch) -> None:
    from kg_pipeline.storage import write_json_immutable
    from kg_pipeline.x1_gold import preflight_gold_from_pilot

    x1_run_pilot, live_dst, sample, _manifest = _seed_temp_pilot_for_preflight(tmp_path, monkeypatch)
    for idx in range(33, 180):
        attempt = live_dst / "attempts" / f"gold_{idx:03d}_1"
        write_json_immutable(attempt / "reservation.json", {"request_key": f"gold_{idx}", "reserved_usd": "0.01"})
        write_json_immutable(attempt / "result.json", {"model_version": "gemini-3.1-flash-lite"})

    pf = preflight_gold_from_pilot(
        live_run_dir=live_dst,
        sample_dir=x1_run_pilot.SAMPLE,
        gold_rows=sample["gold"],
        base_config_path=x1_run_pilot.CONFIG,
        ontology_path=x1_run_pilot.ONTOLOGY,
        amendment_path=x1_run_pilot.AMENDMENT,
        prompt_path=x1_run_pilot.DEFAULT_PROMPT,
        base_locked_files=x1_run_pilot.LOCKED_FILES,
        allow_gold_resume=True,
        v1_local_claims_parquet=x1_run_pilot.V1_LOCAL_CLAIMS,
    )
    assert pf["existing_attempts"] == 180
    assert pf["remaining_primary_attempts"] == 0
    assert pf["v1_local_baseline_articles"] == 40

    with pytest.raises(RebuildBlocked, match="X1_GOLD_BASELINE_MISSING"):
        preflight_gold_from_pilot(
            live_run_dir=live_dst,
            sample_dir=x1_run_pilot.SAMPLE,
            gold_rows=sample["gold"],
            base_config_path=x1_run_pilot.CONFIG,
            ontology_path=x1_run_pilot.ONTOLOGY,
            amendment_path=x1_run_pilot.AMENDMENT,
            prompt_path=x1_run_pilot.DEFAULT_PROMPT,
            base_locked_files=x1_run_pilot.LOCKED_FILES,
            allow_gold_resume=True,
            v1_local_claims_parquet=tmp_path / "missing.parquet",
        )

