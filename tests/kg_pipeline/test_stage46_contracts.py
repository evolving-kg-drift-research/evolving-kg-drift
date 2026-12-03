from __future__ import annotations
import pytest
from kg_pipeline.contracts import table_from_rows, validate_rows
from test_stage46_activation import document, evaluate, review


def test_stage46_typed_tables_preserve_pending_and_accepted_members():
    d = document()
    pending, _, _ = evaluate([d], [])
    accepted, corpus, _ = evaluate([d], [review(d)])
    assert table_from_rows("filter_decisions", pending).num_rows == 1
    assert table_from_rows("filter_decisions", accepted).num_rows == 1
    assert table_from_rows("corpus_filtered", corpus).num_rows == 1
    assert table_from_rows("corpus_filtered", []).num_rows == 0
    pending[0]["filter_decision"] = "INCLUDE"
    with pytest.raises(ValueError):
        validate_rows("filter_decisions", pending)
