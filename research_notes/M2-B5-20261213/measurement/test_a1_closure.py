from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_a1_screening as v  # noqa: E402


def test_zero_sd_and_missing_block() -> None:
    assert v.interval([0.0] * 16, 4) == (0.0, None, None)
    assert v.interval([0.25] * 16, None) == (0.25, None, None)
    with pytest.raises(ValueError):
        v.interval([0.0] * 15, 4)


@pytest.mark.skipif(not v.DEFAULT_OUT.exists(), reason="requires the Dev A1 artifacts")
def test_dev_replay() -> None:
    result = v.verify()
    assert (result["gate1_fails"], result["gate2_fails"]) == (4, 10)
    assert result["errata"] == [
        ["T05->T06", "degree", "bucket_2", "sens", "INCONCLUSIVE"]
    ]
    assert result["crn_authorized"] is True


@pytest.mark.skipif(not v.DEFAULT_OUT.exists(), reason="requires the Dev A1 artifacts")
def test_bad_block_not_authorized() -> None:
    def read(name: str) -> list[dict]:
        with (v.DEFAULT_OUT / name).open(encoding="utf8") as f:
            return list(csv.DictReader(f))

    neg, pos = read("neg_control_blocks.csv"), read("pos_control_blocks.csv")
    pos[0]["sens_q95"] = "0.123"
    with pytest.raises(ValueError, match="sens_q95_mean"):
        v.replay(v.DEFAULT_OUT, neg, pos)
    neg[0]["block"] = "99"
    with pytest.raises(ValueError, match="transition"):
        v.replay(v.DEFAULT_OUT, neg, pos)


def test_runner_threshold() -> None:
    from run_a1_screening import clear_failure

    for limit in (0.3, 0.5, 0.75):
        assert not clear_failure(False, None, limit)
        assert not clear_failure(False, 0.0, limit)
        assert not clear_failure(True, limit, limit)
        assert clear_failure(True, limit - 0.01, limit)
