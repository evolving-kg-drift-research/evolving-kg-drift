from __future__ import annotations

import pytest

from kg_pipeline.role_scope import screen


def run(q, org="Google", tenure=None, status="ASSERTED", rel="works_at"):
    return screen(
        dict(
            subject="An",
            object=org,
            evidence_quote=q,
            attributes={"tenure_cycle_id": tenure},
            relation_id=rel,
            claim_id="c",
        ),
        dict(claim_id="c", assertion_status=status, temporal_eligible=True),
    )


@pytest.mark.parametrize(
    "q,tier",
    [
        ("An, cựu kỹ sư Google", 2),
        ("An từng công tác tại Google", 2),
        ("An là kỹ sư kỳ cựu của Google", 0),
        ("Cựu kỹ sư Google An", 2),
        ("An, cựu CEO GitHub hiện làm tại Google", 0),
        ("An, cựu nhân viên Google và hiện là kỹ sư tại công ty này", 0),
        ("An, nhà sáng lập Google", 0),
        ("Năm 1990, An sáng lập Google", 2),
        ("Google được An thành lập năm 2020", 2),
        ("An đồng sáng lập và cựu CEO Google", 2),
        ("An, cựu sinh viên MIT, đồng sáng lập Google", 0),
        ("An, cựu kỹ sư Apple, là trưởng phòng Google", 0),
    ],
)
def test_scope(q, tier):
    assert run(q)["tier"] == tier


@pytest.mark.parametrize("rel", ["works_at", "is_CEO_of"])
def test_priority(rel):
    for tag in ("former", "former_1", "former_2", "historical"):
        assert run("An tại Google", tenure=tag, rel=rel)["tier"] == 1
        for status in ("NEGATED", "HEDGED"):
            assert run("An tại Google", tenure=tag, status=status, rel=rel)["tier"] == 0
    assert run("An, cựu CEO Google", rel=rel)["tier"] == 2
    assert (
        run("An, cựu CEO Google", tenure="current", rel=rel)["reason"]
        == "CONFLICT_CURRENT_PAST"
    )
    assert run("An, cựu CEO Google", "Apple", rel=rel)["object_absent_in_quote"]
    assert run("An, cựu CEO Google", "Apple", rel=rel)["tier"] == 0


def test_lists_and_coordination():
    q = "An từng làm tại Baidu, Google và OpenAI, trước khi thành lập Anthropic"
    assert all(run(q, org)["tier"] == 2 for org in ["Baidu", "Google", "OpenAI"])
    assert run(q, "Anthropic")["tier"] == 0
    assert run("An, cựu giám đốc AI của Google")["tier"] == 2
    assert run("An, cựu CEO GitHub, nay là giám đốc Google")["tier"] == 0
    assert (
        run("An, cựu giám đốc AI tại Tesla và kỹ sư sáng lập tại Google")["tier"] == 0
    )


@pytest.mark.parametrize(
    "quote,tier",
    [
        ("An, cựu giám đốc Google, bộ phận khác hiện do Bình điều hành tại Google", 2),
        ("An, cựu Phó Chủ tịch sản phẩm và vận hành tại Google", 2),
        ("Ông Brown từng làm việc cho Google", 2),
        ("Brown, người từng làm việc tại Google", 2),
        ("Ông Brownson từng làm việc cho Google", 0),
        ("Anh từng làm việc ở Google", 0),
        ("An, cựu kỹ sư Google, hiện làm tại Google", 0),
    ],
)
def test_v3(quote, tier):
    subject = "Jim Brown" if "Brown" in quote else "An"
    row = screen(
        dict(
            subject=subject,
            object="Google",
            evidence_quote=quote,
            relation_id="works_at",
            claim_id="c",
        ),
        dict(claim_id="c", assertion_status="ASSERTED", temporal_eligible=True),
    )
    assert row["tier"] == tier
