"""Interactive Q&A filler for the Stage 4.6 human calibration review (stdlib only).

Shows each locked body, times the review, asks the rubric questions, builds exact spans
with the same rule as kg_pipeline.review_tools.compute_exact_span, and writes one JSONL row.
Stdlib only on purpose: review_tools imports stage_4_6 (pyarrow, bs4), which may not load here.

Usage:
  python scripts/review_stage46_interactive.py --limit 20
  python scripts/review_stage46_interactive.py --exposed 1,3,13 --exposure-scope "..."
  python scripts/review_stage46_interactive.py --proposals docs/audit/M1-S46-AI-ASSIST-01/responses
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "docs/audit/M1-S46-RUBRIC-V2-01/calibration_review_template_v2.jsonl"
WORKSPACE = ROOT / "outputs/m1_s44_parser_v3_preexec_01/workspace"
ONTOLOGY = ROOT / "config/ontology.yaml"
OPEN_STATUSES = {None, "", "DRAFT", "UNREVIEWED"}


def exact_span(body_text: str, quote: str) -> dict:
    """Same rule as review_tools.compute_exact_span: code point [start, end), UTF-8 SHA-256, unique match."""
    if not quote:
        raise ValueError("Đoạn trích rỗng")
    first = body_text.find(quote)
    if first < 0:
        raise ValueError("Không tìm thấy nguyên văn trong bài")
    if body_text.find(quote, first + 1) >= 0:
        raise ValueError("Đoạn trích xuất hiện nhiều lần; chép dài thêm vài chữ")
    end = first + len(quote)
    return {"start": first, "end": end, "text": quote,
            "text_sha256": hashlib.sha256(body_text[first:end].encode("utf-8")).hexdigest()}


def load_relations(ontology_text: str) -> list[str]:
    """Relation ids = two-space keys inside the top-level `relations:` block."""
    block = ontology_text.split("\nrelations:\n", 1)[1]
    block = re.split(r"\n(?=\S)", block, maxsplit=1)[0]
    return re.findall(r"^  ([A-Za-z_]+):", block, re.M)


def save_row(path: Path, index: int, row: dict) -> None:
    """Replace one line, keep every other line (and its CRLF/LF ending) byte-identical, write atomically."""
    lines = path.read_bytes().splitlines(keepends=True)
    ending = b"\r\n" if lines[index].endswith(b"\r\n") else b"\n"
    lines[index] = json.dumps(row, ensure_ascii=False).encode("utf-8") + ending
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(b"".join(lines))
    os.replace(tmp, path)


def ask(prompt: str, allowed: set[str] | None = None, default: str | None = None) -> str:
    while True:
        value = input(prompt).strip()
        if not value and default is not None:
            return default
        if value and (allowed is None or value.lower() in allowed):
            return value.lower() if allowed else value
        print("  -> Chưa hợp lệ, nhập lại.")


def review_one(row: dict, number: int, total: int, relations: list[str], exposed: bool, scope: str | None,
               reviewer: str, proposals: dict[str, dict] | None = None) -> dict | None:
    raw = (WORKSPACE / row["body_file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["body_text_sha256"]:
        sys.exit(f"DỪNG: hash bài {number:02d} không khớp template, không review bài này.")
    text = raw.decode("utf-8")
    print("\n" + "=" * 78)
    print(f"BÀI {number:02d}/{total} | {row['body_variant_id']} | {len(text)} ký tự | hash khớp")
    print(f"Tệp: {WORKSPACE / row['body_file']}")
    print("=" * 78 + "\n" + text + "\n" + "=" * 78)
    started = time.monotonic()
    print("Đồng hồ đã bắt đầu. Đọc hết bài rồi trả lời.\n")

    while True:
        out = dict(row)
        if ask("Đã đọc toàn văn bài? [c=có / q=thoát không lưu bài này]: ", {"c", "q"}) == "q":
            return None
        out.update(full_body_reviewed=True, body_hash_verified=True)
        accepted = None
        if proposals:  # shown only after the human confirms reading, to limit anchoring
            from stage46_ai_assist import describe

            names = list(proposals)
            for k, name in enumerate(names, 1):
                print(f"\n({k}) {describe(name, proposals[name])}")
            usable = {str(k): name for k, name in enumerate(names, 1) if proposals[name]["fill"]}
            pick = ask(f"\nChấp nhận đề xuất số [{', '.join(usable) or 'không có'}], m=tự điền, q=thoát: ",
                       set(usable) | {"m", "q"})
            if pick == "q":
                return None
            accepted = usable.get(pick)
        if accepted:
            out.update(proposals[accepted]["fill"])
        d = None if accepted else ask("Câu 1 - Chủ đề chính trực tiếp về AI? [c/k/p=PENDING]: ", {"c", "k", "p"})
        if accepted:
            pass
        elif d == "p":
            out.update(review_status="PENDING", pending_reason=ask("Lý do PENDING: "), spans=[], relation_ids=[],
                       domain_relevant=None, ontology_relation_possible=None)
        else:
            out["domain_relevant"] = d == "c"
            out["domain_rationale"] = ask("  Lý do (1-2 câu): ")
            r = ask("Câu 2 - Có quan hệ ontology giữa 2 thực thể CÓ TÊN, đã khẳng định? [c/k/p]: ", {"c", "k", "p"})
            if r == "p":
                out.update(review_status="PENDING", pending_reason=ask("Lý do PENDING: "), spans=[], relation_ids=[],
                           ontology_relation_possible=None)
            else:
                out["ontology_relation_possible"] = r == "c"
                ids: list[str] = []
                if r == "c":
                    print("  " + "  ".join(f"{i}={name}" for i, name in enumerate(relations, 1)))
                    while not ids:
                        picks = [p.strip() for p in ask("  Chọn số quan hệ, cách nhau bởi dấu phẩy: ").split(",")]
                        if all(p.isdigit() and 1 <= int(p) <= len(relations) for p in picks):
                            ids = sorted({relations[int(p) - 1] for p in picks}, key=relations.index)
                        else:
                            print("  -> Số không hợp lệ.")
                out["relation_ids"] = ids
                out["relation_rationale"] = ask("  Lý do (quan hệ nào, giữa ai với ai / vì sao không có): ")
                spans: list[dict] = []
                print("Đoạn trích: dán NGUYÊN VĂN từ bài, Enter trống để kết thúc (cần ít nhất 1).")
                while True:
                    quote = input(f"  Span {len(spans) + 1}: ")
                    if not quote:
                        if spans:
                            break
                        print("  -> Cần ít nhất 1 span.")
                        continue
                    try:
                        spans.append(exact_span(text, quote))
                        print(f"  -> OK [{spans[-1]['start']}, {spans[-1]['end']})")
                    except ValueError as exc:
                        print(f"  -> {exc}")
                out.update(spans=spans, review_status="RESOLVED", pending_reason=None)
        if proposals:
            seen = f"Đã xem đề xuất AI của: {', '.join(proposals)}; " + (
                f"chấp nhận nguyên văn của {accepted}" if accepted else "người review tự điền")
            out["saw_ai_proposals_before_review"] = True
            out["ai_exposure_scope"] = f"{scope}; {seen}" if exposed and scope else seen
        else:
            saw = ask(f"Đã xem đề xuất AI cho bài này trước khi quyết? [c/k] (Enter = {'c' if exposed else 'k'}): ",
                      {"c", "k"}, "c" if exposed else "k") == "c"
            out["saw_ai_proposals_before_review"] = saw
            out["ai_exposure_scope"] = (scope or ask("  Mô tả đã xem gì: ")) if saw else None
        out["reviewer_id"] = reviewer
        out["reviewed_at_utc"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        out["review_duration_seconds"] = int(time.monotonic() - started)
        print("\nTÓM TẮT: " + json.dumps({k: out[k] for k in ("review_status", "domain_relevant",
              "ontology_relation_possible", "relation_ids", "saw_ai_proposals_before_review")}, ensure_ascii=False)
              + f" | {len(out.get('spans') or [])} span | {out['review_duration_seconds']} giây")
        choice = ask("Lưu? [l=lưu / s=sửa lại từ đầu (đồng hồ vẫn chạy) / q=thoát không lưu]: ", {"l", "s", "q"})
        if choice == "l":
            return out
        if choice == "q":
            return None



def main() -> None:
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--template", type=Path, default=TEMPLATE)
    parser.add_argument("--reviewer", default="R01")
    parser.add_argument("--limit", type=int, default=20, help="số bài tối đa trong buổi này")
    parser.add_argument("--exposed", default="", help="số thứ tự bài (1-60) đã bị lộ kết luận AI, ví dụ 1,3,13")
    parser.add_argument("--exposure-scope", default=None, help="mô tả mặc định cho ai_exposure_scope")
    parser.add_argument("--proposals", type=Path, help="thư mục câu trả lời AI: <thư mục>/<tên AI>/*")
    args = parser.parse_args()
    exposed = {int(x) for x in args.exposed.split(",") if x.strip()}
    relations = load_relations(ONTOLOGY.read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in args.template.read_text(encoding="utf-8").splitlines()]
    todo = [i for i, r in enumerate(rows) if r.get("review_status") in OPEN_STATUSES][: args.limit]
    done = len(rows) - len([r for r in rows if r.get("review_status") in OPEN_STATUSES])
    print(f"Template: {args.template} | đã xong {done}/{len(rows)} | buổi này: {len(todo)} bài | reviewer {args.reviewer}")
    proposals: dict = {}
    if args.proposals:
        from stage46_ai_assist import load_proposals

        _, proposals = load_proposals(args.proposals, rows)
        if not proposals:
            sys.exit(f"Không đọc được đề xuất nào trong {args.proposals}")
    for i in todo:
        try:
            result = review_one(rows[i], i + 1, len(rows), relations, i + 1 in exposed, args.exposure_scope,
                                args.reviewer, proposals.get(i + 1))
        except (EOFError, KeyboardInterrupt):
            result = None
        if result is None:
            print("Đã thoát, bài này chưa lưu. Lần chạy sau sẽ tiếp tục từ bài này.")
            return
        save_row(args.template, i, result)
        rows[i] = result
        print(f"Đã lưu bài {i + 1:02d}.")
    print("Hết buổi. Không quay lại sửa phiếu đã lưu.")


if __name__ == "__main__":
    main()
