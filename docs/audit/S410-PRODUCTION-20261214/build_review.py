from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SAMPLE = ROOT / "outputs/m1_s410_readiness_20261213_v2/works_at_sample.json"
QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
BODY = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
OUT = ROOT / "outputs/m1_works_at_review_20261214"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    raw = SAMPLE.read_bytes()
    if sha(raw) != "ca23f0d1b77bb5c272dc9e7d5e15d4fc49f24df11e41dbe9f10bc8f4026b0db0":
        raise ValueError("Sample hash")
    rows = json.loads(raw)
    queue = {
        a["body_variant_id"]: a
        for a in map(json.loads, QUEUE.read_bytes().splitlines())
    }
    texts = {}
    for row in rows:
        aid = row["body_variant_id"]
        article = queue[aid]
        body = (BODY / article["body_file"]).read_text(encoding="utf8")
        quote = body[row["start"] : row["end"]]
        if (
            sha(body.encode()) != article["body_text_sha256"]
            or quote != row["evidence_quote"]
            or sha(quote.encode()) != row["quote_sha256"]
            or row["assertion_status"] != "ASSERTED"
        ):
            raise ValueError(row["claim_id"])
        texts[aid] = body
    if len(texts) != 134 or len(rows) != 146:
        raise ValueError("Coverage")
    template = (HERE / "works_at.html").read_text(encoding="utf8")
    payload = json.dumps(
        dict(hash=sha(raw), rows=rows, text=texts), ensure_ascii=False
    ).replace("<", "\\u003c")
    content = template.replace("__PACK__", payload).encode()
    OUT.mkdir(exist_ok=False)
    (OUT / "review.html").write_bytes(content)
    meta = dict(
        sample_sha256=sha(raw),
        articles=len(texts),
        claims=len(rows),
        template_sha256=sha(template.encode()),
        review_sha256=sha(content),
        queue_sha256=sha(QUEUE.read_bytes()),
        purpose="offline proposals only",
        git_commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
    )
    (OUT / "review_manifest.json").write_text(
        json.dumps(meta, indent=2), encoding="utf8"
    )
    print(meta)


if __name__ == "__main__":
    main()
