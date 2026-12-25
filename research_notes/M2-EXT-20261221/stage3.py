"""Single local E3 job: train, verify and score. No stage transition."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from execute import OUT, run, validate_manifest, now
from external import dump, sha, require
from evaluate import analyze


def main(pin: str) -> None:
    folder = OUT / "e3"
    result = OUT / "analysis_e3"
    review = OUT / "e2/e2_review.json"
    reg = json.loads((folder / "registration.json").read_bytes())
    require(
        reg["config"]["review"] == sha(review) and reg["stage"] == "E3",
        "review binding",
    )
    scorer = Path(__file__).with_name("evaluate.py")
    digest = json.loads(review.read_bytes())["score_code"]
    require(
        sha(scorer) == digest and not result.exists(), "score version or destination"
    )
    print("E3 start", now(), pin, flush=True)
    run(folder, pin)
    require(
        sha(scorer) == digest and len(list(folder.glob("*.receipt"))) == 48,
        "score version or inventory",
    )
    print("E3 training complete", now(), flush=True)
    analyze(folder, result, pin)
    validate_manifest(result)
    summary = json.loads((result / "summary.json").read_bytes())
    require(sum(summary["counts"].values()) == 57, "incomplete cells")
    dump(
        OUT / "e3_status.json",
        dict(
            stage="E3",
            finished=now(),
            models=864,
            counts=summary["counts"],
            summary_sha256=sha(result / "summary.json"),
            manifest=sha(result / "manifest.json"),
            certification=False,
        ),
    )
    print("E3 scored", now(), summary["counts"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
