"""Regression tests for Ontology 2.0 Vietnamese QA question templates (Option A)."""
from __future__ import annotations

from evaluation.qa_questions import (
    RELATION_TEMPLATES_1HOP,
    RELATION_TEMPLATES_1HOP_V2,
    RELATION_TEMPLATES_2HOP,
    RELATION_TEMPLATES_2HOP_V2,
    format_1hop_question,
    format_2hop_question,
    format_qa_question,
)


def test_v2_templates_completeness_and_separation():
    expected_v2 = set(RELATION_TEMPLATES_1HOP.keys()) | {"developed_by"}
    assert len(expected_v2) == 11
    assert set(RELATION_TEMPLATES_1HOP_V2.keys()) == expected_v2

    expected_2hop_v2 = set(RELATION_TEMPLATES_2HOP.keys()) | {
        ("developed_by", "partners_with"),
        ("integrated_into", "developed_by"),
        ("based_on", "developed_by"),
    }
    assert set(RELATION_TEMPLATES_2HOP_V2.keys()) == expected_2hop_v2


def test_v2_released_by_only_uses_commercial_release_phrase():
    rel_tmpl = RELATION_TEMPLATES_1HOP_V2["released_by"]
    assert "phát hành thương mại" in rel_tmpl
    assert "nghiên cứu" not in rel_tmpl
    assert "công bố" not in rel_tmpl

    q_model = format_1hop_question("GPT-5", "released_by", ontology_version="2.0")
    assert "phát hành thương mại" in q_model
    assert "nghiên cứu" not in q_model
    assert "công bố" not in q_model

    q_dev = format_1hop_question("DeepSeek-R1", "developed_by", ontology_version="2.0")
    assert "nghiên cứu và phát triển" in q_dev

    q_2hop_rel = format_2hop_question("Nomi", ["integrated_into", "released_by"], ontology_version="2.0")
    assert "phát hành thương mại" in q_2hop_rel
    assert "nghiên cứu" not in q_2hop_rel

    q_2hop_dev = format_qa_question("Nomi", ["integrated_into", "developed_by"], ontology_version="2.0")
    assert "nghiên cứu và phát triển" in q_2hop_dev


def test_v11_default_backward_compatibility_preserved():
    assert "nghiên cứu và phát hành" in format_1hop_question("GPT-4o", "released_by")
    assert "nghiên cứu và phát hành" in format_qa_question("Nomi", ["integrated_into", "released_by"])
