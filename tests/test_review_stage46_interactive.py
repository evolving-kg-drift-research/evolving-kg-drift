from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("rsi", ROOT / "scripts/review_stage46_interactive.py")
rsi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rsi)


def test_exact_span_uses_code_points_and_utf8_hash() -> None:
    text = "Ông Nguyễn Văn A, CEO của Công ty Đ. Hết."
    span = rsi.exact_span(text, "CEO của Công ty Đ")
    assert text[span["start"]:span["end"]] == "CEO của Công ty Đ"
    assert span["start"] == text.index("CEO")
    assert span["text_sha256"] == hashlib.sha256("CEO của Công ty Đ".encode("utf-8")).hexdigest()


@pytest.mark.parametrize("quote", ["", "không có trong bài", "AI"])
def test_exact_span_rejects_empty_missing_and_repeated(quote: str) -> None:
    with pytest.raises(ValueError):
        rsi.exact_span("AI và AI", quote)


def test_load_relations_reads_the_eleven_ontology_relations() -> None:
    relations = rsi.load_relations((ROOT / "config/ontology.yaml").read_text(encoding="utf-8"))
    assert len(relations) == 11
    assert {"works_at", "is_CEO_of", "developed_by", "integrated_into"} <= set(relations)


@pytest.mark.parametrize("eol", [b"\n", b"\r\n"])
def test_save_row_replaces_one_line_and_keeps_others_byte_identical(tmp_path: Path, eol: bytes) -> None:
    path = tmp_path / "t.jsonl"
    path.write_bytes(b'{"a": 1}' + eol + b'{"b": "x"}' + eol + b'{"c": 3}' + eol)
    rsi.save_row(path, 1, {"b": "đã điền"})
    lines = path.read_bytes().splitlines(keepends=True)
    assert lines[0] == b'{"a": 1}' + eol and lines[2] == b'{"c": 3}' + eol
    assert lines[1].endswith(eol) and json.loads(lines[1]) == {"b": "đã điền"}
    assert not (tmp_path / "t.jsonl.tmp").exists()


def test_ai_answers_are_parsed_and_only_verified_ones_can_be_accepted() -> None:
    spec = importlib.util.spec_from_file_location("assist", ROOT / "scripts/stage46_ai_assist.py")
    assist = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assist)
    body = "Công ty A phát hành mô hình B. Ông C làm việc tại Công ty A."
    row = {"body_text_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()}
    answer = {"stt": 1, "sha8": row["body_text_sha256"][:8], "domain_relevant": True, "domain_rationale": "x",
              "ontology_relation_possible": True, "relation_rationale": "y", "evidence_quotes": [],
              "relations": [{"relation_id": "works_at", "quote": "Ông C làm việc tại Công ty A"}]}
    wrapped = "Trả lời:\n```json\n" + json.dumps([answer, answer], ensure_ascii=False) + "\n```"
    assert assist.parse_objects(wrapped) == [answer, answer]
    good = assist.check(answer, row, body, ["works_at"])
    assert good["fill"]["relation_ids"] == ["works_at"] and len(good["fill"]["spans"]) == 1
    made_up = {**answer, "relations": [{"relation_id": "works_at", "quote": "không có trong bài"}],
               "evidence_quotes": ["Công ty A phát hành mô hình B"]}
    assert assist.check(made_up, row, body, ["works_at"])["fill"] is None
    assert assist.check({**answer, "sha8": "00000000"}, row, body, ["works_at"])["fill"] is None
    unsure = {**answer, "ontology_relation_possible": None, "relations": [], "doubt": "chưa rõ"}
    assert assist.check(unsure, row, body, ["works_at"])["fill"]["review_status"] == "PENDING"
