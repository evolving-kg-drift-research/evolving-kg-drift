"""Offline HTML sheet for adjudicating the 60 Stage 4.6 calibration articles (stdlib only).

  python scripts/stage46_adjudication_html.py build            # writes outputs/m1_s46_adjudication/phieu_phan_xu.html
  python scripts/stage46_adjudication_html.py review FILE      # second-pass sheet: phieu_xem_lai.html beside FILE
  python scripts/stage46_adjudication_html.py import FILE      # check an exported JSON, write nothing
  python scripts/stage46_adjudication_html.py import FILE --apply
  python scripts/stage46_adjudication_html.py selftest

The HTML holds full article bodies: keep it local (outputs/ is git-ignored).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

from review_stage46_interactive import (
    ONTOLOGY,
    OPEN_STATUSES,
    ROOT,
    TEMPLATE,
    WORKSPACE,
    exact_span,
    load_relations,
    save_row,
)

AUDIT = ROOT / "docs/audit"
CLAUDE = AUDIT / "M1-S46-AI-ASSIST-01/responses/claude-sonnet-5-5_da-xem-ai-01-02"
EXTERNAL = AUDIT / "M1-S46-AI-ASSIST-01/external/ai_ngoai_01_raw.md"
OUT = ROOT / "outputs/m1_s46_adjudication/phieu_phan_xu.html"
SCHEMA = "s46_adjudication_html_v1"
SCHEMA_QUEUE_BLIND = "s46_queue_blind_html_v1"
SCOPE = "Đã xem đối chiếu AI bản 01, 02, lượt đọc lại của Claude (VAN_DE_CAN_KIEM_TRA.md) và AI ngoài 01"

# Mirrors the table in rubric_v2_addendum_01.md: Claude's answers after the Q1-Q13 rules.
AFTER_RULES = {
    3: ("domain", "pending", "AI là yếu tố làm tăng lừa đảo, hai đoạn (Q2)"),
    13: ("domain", "pending", "AI đứng đầu danh mục công nghệ chiến lược; Q1–Q4 không phủ"),
    31: ("domain", "pending", "AI là công cụ của tin tặc, ba đoạn (Q2)"),
    40: ("domain", "pending", "Hai đoạn cuối phân tích vai trò AI (Q2)"),
    45: ("domain", "pending", "Siêu máy tính đa dụng, AI là một trong các ứng dụng"),
    29: ("relation", "yes", "“Apple Watch với màn hình gập của Apple” (Q5, Q10)"),
    57: ("relation", "no", "Giao thức không phải phần mềm (Q8)"),
}
# Bài 29 moved to "yes" by the rules, so it needs the relation Claude had left out.
ADDED = {29: {"relation_id": "developed_by", "subject": "Apple Watch", "object": "Apple",
              "quote": "Apple Watch với màn hình gập của Apple"}}
WORD = {True: "yes", False: "no", None: "pending"}


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def body_of(row: dict) -> str:
    raw = (WORKSPACE / row["body_file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["body_text_sha256"]:
        sys.exit(f"DỪNG: hash bài không khớp template: {row['body_file']}")
    return raw.decode("utf-8")


def claude_answers() -> dict[int, dict]:
    return {a["stt"]: a for f in sorted(CLAUDE.glob("batch_*.json")) for a in json.loads(f.read_text("utf-8"))}


def external_answers() -> dict[int, dict]:
    if not EXTERNAL.exists():
        return {}
    text = EXTERNAL.read_text(encoding="utf-8").replace("$\\rightarrow$", "→").replace("$\\leftrightarrow$", "↔")
    hits = list(re.finditer(r"(\d{2})([0-9a-f]{8})(true|false)(true|false|null)", text))
    value = {"true": "yes", "false": "no", "null": "pending"}
    out = {}
    for i, h in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else text.index("Tổng kết phân xử")
        cell = re.split(r"Phần \d:", text[h.end():end])[0]
        relations, sep, analysis = cell.partition("Miền")
        lines = [s.strip() for s in relations.split("•") if s.strip()] + [(sep + analysis).strip()]
        out[int(h[1])] = {"domain": value[h[3]], "relation": value[h[4]], "lines": lines}
    return out


def collect() -> list[dict]:
    rows = jsonl(TEMPLATE)
    v1 = {r["body_text_sha256"]: r["proposal"]
          for r in jsonl(AUDIT / "M1-S46-AI-CALIBRATION-REVIEW-01/ai_review_draft.jsonl")}
    v2 = {r["body_text_sha256"]: r
          for r in jsonl(AUDIT / "M1-S46-AI-CALIBRATION-REVIEW-02/ai_review_v2_advisory.jsonl")}
    mine, outside = claude_answers(), external_answers()
    articles = []
    for n, row in enumerate(rows, 1):
        body, h, c = body_of(row), row["body_text_sha256"], mine[n]
        final = {"domain": WORD[c["domain_relevant"]], "relation": WORD[c["ontology_relation_possible"]]}
        note = ""
        if n in AFTER_RULES:
            field, new, why = AFTER_RULES[n]
            final[field], note = new, f"Đã đổi theo quy tắc: {why}"
        if n == 37:
            note = "Claude đề nghị chuyển sang PENDING (hai AI lệch, đều thấy là ca biên); chưa áp"
        relations = c["relations"] + ([ADDED[n]] if n in ADDED else [])
        rationale = note if n in AFTER_RULES and AFTER_RULES[n][0] == "relation" else c["relation_rationale"]
        quotes = []
        for q in [r["quote"] for r in relations] + c.get("evidence_quotes", [])[:1]:
            try:
                exact_span(body, q)
            except ValueError:
                continue
            quotes.append(q)
        opinions = [{
            "name": "Claude (đã xem AI 01, 02) — sau quy tắc", **final,
            "lines": [x for x in (note, "Miền: " + c["domain_rationale"], "Quan hệ: " + c["relation_rationale"]) if x]
            + [f"{r['subject']} → {r['relation_id']} → {r['object']} | “{r['quote']}”" for r in relations]
            + [f"Phản biện: {c['counter_argument']}"] + ([f"Chỗ ngờ: {c['doubt']}"] if c["doubt"] else []),
        }]
        if n in outside:
            opinions.append({"name": "AI ngoài 01 (không đọc dự án; chưa biết quy tắc Q1–Q13)", **outside[n]})
        a, b = v1[h], v2[h]
        opinions.append({
            "name": "AI bản 01", "domain": WORD[a["domain_relevant"]],
            "relation": WORD[a["ontology_relation_possible"]],
            "lines": [f"Miền: {a.get('domain_rationale') or ''}"]
            + [f"{x['subject_mention']} → {x['relation_id']} → {x['object_mention']}" for x in a["candidate_relations"]],
        })
        opinions.append({
            "name": "AI bản 02", "domain": WORD[b["domain_relevant"]],
            "relation": WORD[b["ontology_relation_possible"]],
            "lines": [f"Miền: {b.get('domain_rationale') or ''}"]
            + list(b["advisory_notes"].get("candidate_triples") or []),
        })
        first_two = opinions[:2]
        articles.append({
            "n": n, "sha": h, "body": body, "meta": f"{row['calibration_stratum']} | {row['calibration_month']}",
            "title": next((s for s in body.splitlines() if s.strip()), "")[:110],
            "status": row.get("review_status"), "opinions": opinions,
            "split": [k for k in ("domain", "relation") if len({o[k] for o in first_two}) > 1],
            "fill": {
                **final, "ids": sorted({r["relation_id"] for r in relations}) if final["relation"] == "yes" else [],
                "domain_rationale": c["domain_rationale"], "relation_rationale": rationale,
                "quotes": quotes, "pending_reason": note if "pending" in final.values() else "",
            },
        })
    return articles


def collect_queue(queue_path: Path, workspace: Path = WORKSPACE) -> list[dict]:
    """Read any Stage 4.6 JSONL queue for blind human review (no AI opinions, no 60-article hardcoding)."""
    rows = jsonl(queue_path)
    articles = []
    for n, row in enumerate(rows, 1):
        body_path = workspace / row["body_file"]
        body = body_path.read_text(encoding="utf-8")
        actual_sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
        expected_sha = row["body_text_sha256"]
        if actual_sha != expected_sha:
            raise ValueError(f"Bài {n} ({row.get('body_variant_id')}): sha không khớp ({actual_sha} != {expected_sha})")
        meta_parts = [
            str(row.get("body_variant_id") or ""),
            str(row.get("calibration_stratum") or row.get("source_id") or ""),
            str(row.get("calibration_month") or row.get("publication_day") or ""),
        ]
        articles.append({
            "n": n,
            "body_variant_id": row.get("body_variant_id"),
            "sha": expected_sha,
            "body": body,
            "meta": " | ".join(p for p in meta_parts if p),
            "title": next((s for s in body.splitlines() if s.strip()), "")[:110],
            "status": row.get("review_status"),
            "opinions": [],
            "split": [],
            "fill": {"domain": "", "relation": "", "ids": [], "domain_rationale": "", "relation_rationale": "",
                     "quotes": [], "pending_reason": ""},
        })
    return articles


def build_queue_blind(
    queue_path: Path,
    workspace: Path = WORKSPACE,
    out_dir: Path | None = None,
    chunk_size: int = 50,
) -> list[Path]:
    """Generate chunked blind HTML review sheets for a general queue or n=200 FNR sample."""
    if chunk_size <= 0:
        raise ValueError("chunk_size phải > 0")
    articles = collect_queue(queue_path, workspace)
    target_dir = out_dir or (ROOT / "outputs/m1_s46_queue_blind")
    target_dir.mkdir(parents=True, exist_ok=True)
    relations = load_relations(ONTOLOGY.read_text(encoding="utf-8"))
    rules = (
        (AUDIT / "M1-S46-RUBRIC-V2-01/rubric_v2_addendum_01.md")
        .read_text(encoding="utf-8")
        .split("## Câu 1", 1)[1]
        .split("## Áp vào", 1)[0]
    )
    written: list[Path] = []
    for idx in range(0, len(articles), chunk_size):
        chunk = articles[idx : idx + chunk_size]
        batch_no = idx // chunk_size + 1
        data = {
            "schema": SCHEMA_QUEUE_BLIND,
            "blind": True,
            "batch": batch_no,
            "total": len(articles),
            "relations": relations,
            "rules": rules,
            "articles": chunk,
        }
        payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        out_path = target_dir / f"batch_{batch_no:03d}.html"
        out_path.write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
        written.append(out_path)
    print(f"{target_dir} | {len(articles)} bài | {len(written)} lô (chunk_size={chunk_size}, blind=True)")
    return written


def build(answers: Path | None = None) -> None:
    """The full sheet, or, given an export, a second-pass sheet beside it for the articles in xung_dot.json."""
    data = {"schema": SCHEMA, "relations": load_relations(ONTOLOGY.read_text(encoding="utf-8")),
            "rules": (AUDIT / "M1-S46-RUBRIC-V2-01/rubric_v2_addendum_01.md").read_text(encoding="utf-8")
            .split("## Câu 1", 1)[1].split("## Áp vào", 1)[0],
            "articles": collect()}
    out = OUT
    if answers:
        raw = answers.read_bytes()
        export = json.loads(raw)
        issues = json.loads(answers.with_name("xung_dot.json").read_text(encoding="utf-8"))
        data["articles"] = pick_conflicts(data["articles"], export, issues)
        data["review"] = {"of": hashlib.sha256(raw).hexdigest()[:16], "reviewer": export["reviewer"],
                          "previous": export["answers"], "groups": issues["groups"]}
        out = answers.with_name("phieu_xem_lai.html")
    # "<" is escaped so article text can never close the script tag.
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
    print(f"{out} | {len(data['articles'])} bài | lệch Claude/AI ngoài: "
          f"{[a['n'] for a in data['articles'] if a['split']]}")


def pick_conflicts(articles: list, export: dict, issues: dict) -> list:
    """Articles named in the issue file, in group order. Raises ValueError if the export does not match them."""
    out = [dict(a, issue=issues["items"][str(a["n"])]) for a in articles if str(a["n"]) in issues["items"]]
    if len(out) != len(issues["items"]):
        raise ValueError("tệp xung đột có số bài không tồn tại")
    for a in out:
        if export["answers"].get(str(a["n"]), {}).get("sha") != a["sha"]:
            raise ValueError(f"bài {a['n']}: tệp xuất thiếu câu trả lời hoặc sha không khớp")
    return sorted(out, key=lambda a: (a["issue"]["group"], a["n"]))


def to_row(
    row: dict,
    a: dict,
    body: str,
    reviewer: str,
    second_pass: bool = False,
    *,
    blind: bool = False,
) -> dict:
    """One exported answer -> one template row, same shape as review_stage46_interactive. Raises ValueError."""
    if a.get("sha") != row["body_text_sha256"]:
        raise ValueError("sha của bài không khớp template")
    if not a.get("read"):
        raise ValueError("chưa xác nhận đọc toàn bài")
    out = dict(row, full_body_reviewed=True, body_hash_verified=True, reviewer_id=reviewer,
               reviewed_at_utc=a["saved_at"], review_duration_seconds=int(a["seconds"]))
    if blind:
        out.update(saw_ai_proposals_before_review=False, ai_exposure_scope=None)
    else:
        seen = "chép từ đề xuất Claude rồi người review chốt" if a.get("filled_from") else "người review tự điền"
        if a.get("ai_opened"):
            seen += "; đã mở đề xuất AI trong phiếu"
        if second_pass:
            seen += "; đã xem đối chiếu phiếu của Claude (DOI_CHIEU_phieu_cua_ban.md)"
            if a.get("rechecked"):
                seen += "; đã xem lại bài này trong phiếu xem lại"
        out.update(saw_ai_proposals_before_review=True, ai_exposure_scope=f"{SCOPE}; {seen}")
    domain, relation = a.get("domain"), a.get("relation")
    if domain not in ("yes", "no", "pending"):
        raise ValueError("chưa trả lời câu 1")
    if domain != "pending" and relation not in ("yes", "no", "pending"):
        raise ValueError("chưa trả lời câu 2")
    if "pending" in (domain, relation):
        if not a.get("pending_reason", "").strip():
            raise ValueError("PENDING cần lý do")
        known = domain != "pending"
        out.update(review_status="PENDING", pending_reason=a["pending_reason"].strip(), spans=[], relation_ids=[],
                   domain_relevant=domain == "yes" if known else None, ontology_relation_possible=None,
                   domain_rationale=a.get("domain_rationale", "").strip() or None)
        return out
    for key, label in (("domain_rationale", "lý do câu 1"), ("relation_rationale", "lý do câu 2")):
        if not a.get(key, "").strip():
            raise ValueError(f"thiếu {label}")
    ids = a.get("ids") or []
    allowed = load_relations(ONTOLOGY.read_text(encoding="utf-8"))
    if (relation == "yes") != bool(ids) or any(i not in allowed for i in ids):
        raise ValueError("câu 2 'có' phải kèm quan hệ hợp lệ, 'không' thì không được kèm")
    if not a.get("quotes"):
        raise ValueError("cần ít nhất 1 đoạn trích")
    out.update(review_status="RESOLVED", pending_reason=None, domain_relevant=domain == "yes",
               ontology_relation_possible=relation == "yes", relation_ids=sorted(ids, key=allowed.index),
               domain_rationale=a["domain_rationale"].strip(), relation_rationale=a["relation_rationale"].strip(),
               spans=[exact_span(body, q) for q in a["quotes"]])
    return out


def import_answers(
    path: Path,
    apply: bool,
    template: Path = TEMPLATE,
    workspace: Path = WORKSPACE,
) -> None:
    export = json.loads(path.read_text(encoding="utf-8"))
    schema = export.get("schema")
    if schema not in (SCHEMA, SCHEMA_QUEUE_BLIND) or not export.get("reviewer", "").strip():
        sys.exit("DỪNG: tệp không đúng định dạng hoặc thiếu mã người review")
    blind = schema == SCHEMA_QUEUE_BLIND
    rows, ready, errors = jsonl(template), [], []
    for key, answer in sorted(export["answers"].items(), key=lambda kv: int(kv[0])):
        if not answer.get("done"):
            continue
        i = int(key) - 1
        if rows[i].get("review_status") not in OPEN_STATUSES:
            print(f"Bài {key}: đã có phiếu, bỏ qua (không ghi đè)")
            continue
        try:
            body = (workspace / rows[i]["body_file"]).read_text(encoding="utf-8")
            ready.append((
                i,
                to_row(
                    rows[i],
                    answer,
                    body,
                    export["reviewer"].strip(),
                    second_pass=bool(export.get("review_of")),
                    blind=blind,
                ),
            ))
        except (ValueError, KeyError) as exc:
            errors.append(f"Bài {key}: {exc}")
    print(*errors, sep="\n")
    pending = sum(r["review_status"] == "PENDING" for _, r in ready)
    print(f"Hợp lệ: {len(ready)} (PENDING {pending}) | lỗi: {len(errors)}")
    if errors:
        sys.exit("Có lỗi nên không ghi gì. Sửa trong phiếu HTML rồi xuất lại.")
    if not apply:
        print("Chạy thử, chưa ghi. Thêm --apply để ghi vào phiếu.")
        return
    for i, row in ready:
        save_row(template, i, row)
    print(f"Đã ghi {len(ready)} bài vào {template}")


def selftest() -> None:
    body = "Ông A là CEO công ty B. AI."
    row = {"body_text_sha256": "x", "review_status": "DRAFT"}
    good = {"sha": "x", "read": True, "saved_at": "2026-12-05T00:00:00Z", "seconds": 5, "domain": "no",
            "relation": "yes", "ids": ["is_CEO_of"], "domain_rationale": "d", "relation_rationale": "r",
            "quotes": ["Ông A là CEO công ty B"]}
    assert to_row(row, good, body, "R01")["spans"][0]["start"] == 0
    assert to_row(row, {**good, "domain": "pending", "pending_reason": "biên"}, body, "R01")["spans"] == []
    for change in ({"quotes": ["không có"]}, {"ids": []}, {"read": False}, {"sha": "y"}, {"domain": "pending"},
                   {"relation": None}, {"ids": ["founded_by"]}):
        try:
            to_row(row, {**good, **change}, body, "R01")
        except ValueError:
            continue
        raise AssertionError(f"phải từ chối: {change}")
    assert "xem lại" not in to_row(row, good, body, "R01")["ai_exposure_scope"]
    again = to_row(row, {**good, "rechecked": True}, body, "R01", second_pass=True)["ai_exposure_scope"]
    assert "DOI_CHIEU_phieu_cua_ban.md" in again and "đã xem lại bài này" in again
    articles = [{"n": n, "sha": str(n)} for n in (1, 2, 3)]
    export = {"answers": {str(n): {"sha": str(n)} for n in (1, 2, 3)}}
    issues = {"items": {"1": {"group": "2"}, "3": {"group": "1"}}}
    assert [a["n"] for a in pick_conflicts(articles, export, issues)] == [3, 1]
    for bad_export, bad_issues in (({"answers": {}}, issues), (export, {"items": {"9": {"group": "1"}}})):
        try:
            pick_conflicts(articles, bad_export, bad_issues)
        except ValueError:
            continue
        raise AssertionError("phải từ chối tệp xung đột không khớp")
    blind_row = to_row(row, good, body, "R02", blind=True)
    assert blind_row["saw_ai_proposals_before_review"] is False
    assert blind_row["ai_exposure_scope"] is None
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        body1 = "OpenAI ra mắt GPT-5 mới."
        body2 = "Bài viết về bóng đá cuối tuần."
        (tmp_path / "b1.txt").write_text(body1, encoding="utf-8")
        (tmp_path / "b2.txt").write_text(body2, encoding="utf-8")
        q_path = tmp_path / "queue.jsonl"
        q_rows = [
            {
                "body_variant_id": "bv_1",
                "body_file": "b1.txt",
                "body_text_sha256": hashlib.sha256(body1.encode("utf-8")).hexdigest(),
                "review_status": "DRAFT",
            },
            {
                "body_variant_id": "bv_2",
                "body_file": "b2.txt",
                "body_text_sha256": hashlib.sha256(body2.encode("utf-8")).hexdigest(),
                "review_status": "DRAFT",
            },
        ]
        q_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in q_rows) + "\n", encoding="utf-8")
        batches = build_queue_blind(q_path, workspace=tmp_path, out_dir=tmp_path / "out", chunk_size=1)
        assert len(batches) == 2
        html_text = batches[0].read_text(encoding="utf-8")
        assert SCHEMA_QUEUE_BLIND in html_text and '"opinions": []' in html_text
        assert '"batch": 1' in html_text and '"total": 2' in html_text
        assert 'id="ai_section"' in html_text and "if (D.blind) return;" in html_text
    print("selftest OK")


PAGE = r"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phiếu phân xử 60 bài — Stage 4.6</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1c2330;--mute:#5d6778;--line:#d9dee7;--acc:#1d5fd1;--ok:#18794e;--warn:#9a5b00}
*{box-sizing:border-box}
body{margin:0;font:15px/1.55 "Segoe UI",system-ui,sans-serif;background:var(--bg);color:var(--ink)}
header{display:flex;gap:12px;flex-wrap:wrap;align-items:center;padding:8px 14px;background:var(--card);border-bottom:1px solid var(--line)}
header b{margin-right:auto}
button,select,input,textarea{font:inherit;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:5px 10px}
button{cursor:pointer}button.main{background:var(--acc);border-color:var(--acc);color:#fff}button:disabled{opacity:.5;cursor:not-allowed}
:focus-visible{outline:3px solid var(--acc);outline-offset:1px}
main{display:grid;grid-template-columns:250px minmax(0,1.3fr) minmax(0,1fr);height:calc(100vh - 54px)}
main>*{overflow:auto;padding:12px}
nav{border-right:1px solid var(--line);background:var(--card)}
nav button{display:block;width:100%;text-align:left;margin-bottom:4px;font-size:13px}
nav button[aria-current=true]{border-color:var(--acc);box-shadow:inset 4px 0 var(--acc)}
.tag{display:inline-block;font-size:12px;border:1px solid currentColor;border-radius:10px;padding:0 6px;margin-left:4px}
.done{color:var(--ok)}.split{color:var(--warn)}
#body{white-space:pre-wrap;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:18px 22px;max-width:75ch;margin:0 auto;font-size:16px;line-height:1.8}
label:has(textarea){display:block;margin:0 0 10px}
section{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px;margin-bottom:12px}
h2{font-size:15px;margin:0 0 8px}textarea{width:100%;min-height:54px}
fieldset{border:0;padding:0;margin:0 0 10px}legend{font-weight:600;padding:0}label{margin-right:12px;display:inline-block}
.quote{display:flex;gap:6px;align-items:flex-start;border-left:3px solid var(--acc);padding-left:8px;margin:6px 0}
.quote span{flex:1;overflow-wrap:anywhere}
details{border-top:1px solid var(--line);padding:6px 0}summary{cursor:pointer;font-weight:600}
li{overflow-wrap:anywhere}pre{white-space:pre-wrap;font:13px/1.5 inherit;margin:6px 0 0}
#msg{color:var(--warn);font-weight:600;min-height:1.5em}
@media(max-width:1000px){main{display:block;height:auto}}
</style></head><body>
<header><b>Phân xử 60 bài hiệu chuẩn Stage 4.6</b>
<span id="count"></span>
<label>Mã người review <input id="reviewer" size="6" value="R01"></label>
<select id="filter" aria-label="Lọc danh sách"><option value="all">Tất cả</option><option value="split">Hai AI lệch</option><option value="todo">Chưa chốt</option></select>
<label class="tag"><input type="file" id="load" accept=".json" hidden>Nạp bản đã xuất</label>
<button class="main" id="export">Xuất kết quả (JSON)</button></header>
<main>
<nav id="list" aria-label="Danh sách bài"></nav>
<article><p id="meta"></p><div id="body"></div></article>
<aside>
<section id="note" hidden><h2 id="note_group"></h2><p id="note_text"></p><p id="note_prev"></p>
<button id="restore">Khôi phục câu trả lời cũ</button></section>
<section><details><summary>Quy tắc đã chốt (Q1–Q13)</summary><pre id="rules"></pre></details></section>
<section id="form"><h2>Phiếu của bạn</h2>
<label><input type="checkbox" id="read"> <b>Tôi đã đọc toàn bài</b> <span id="read_hint">(mở đề xuất AI và nút chốt)</span></label>
<fieldset id="domain"><legend>Câu 1 — Bài liên quan trực tiếp đến AI?</legend></fieldset>
<label>Lý do câu 1<textarea id="domain_rationale"></textarea></label>
<fieldset id="relation"><legend>Câu 2 — Có quan hệ ontology giữa hai thực thể có tên?</legend></fieldset>
<fieldset id="ids"><legend>Quan hệ (khi câu 2 là Có)</legend></fieldset>
<label>Lý do câu 2<textarea id="relation_rationale"></textarea></label>
<p><button id="addq">Thêm đoạn đang bôi đen làm trích dẫn</button></p><div id="quotes"></div>
<label>Lý do PENDING (khi chọn Chưa đủ căn cứ)<textarea id="pending_reason"></textarea></label>
<p id="msg" role="status"></p>
<button class="main" id="done">Chốt bài này</button> <button id="next">Bài tiếp →</button>
</section>
<section id="ai_section"><h2>Ý kiến AI (tư vấn, không phải đáp án)</h2><div id="ai"></div></section>
</aside></main>
<script type="application/json" id="data">__DATA__</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const $ = id => document.getElementById(id);
const WORD = {yes:"Có", no:"Không", pending:"Chưa đủ căn cứ"};
const R = D.review;  // set only on the second-pass page for conflicting answers
const KEY = D.schema + ":" + (R ? "review:" + R.of : D.articles.map(a => a.sha.slice(0,2)).join(""));
let S = R ? {reviewer:R.reviewer, answers:structuredClone(R.previous)} : {reviewer:"R01", answers:{}};
try { S = JSON.parse(localStorage.getItem(KEY)) || S; } catch (e) {}
let cur = D.articles[0], tick = Date.now();
const ans = (a = cur) => S.answers[a.n] ||= {sha:a.sha, read:false, ids:[], quotes:[], seconds:0, done:false};
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
function save() {
  try { localStorage.setItem(KEY, JSON.stringify(S)); }
  catch (e) { $("msg").textContent = "Trình duyệt không lưu tự động được: hãy Xuất kết quả thường xuyên."; }
}
function clock() {
  const now = Date.now();
  if (!document.hidden && !settled(ans())) ans().seconds += Math.min((now - tick) / 1000, 60);
  tick = now;
}
function settled(x) { return Boolean(x && (R ? x.rechecked : x.done)); }
function keep(a) {
  const mode = $("filter").value;
  if (mode === "split") return a.split.length > 0;
  if (mode === "todo") return !settled(S.answers[a.n]);
  return mode === "all" || a.issue.group === mode.slice(1);
}
function changed(msg = "") { ans().done = false; delete ans().rechecked; $("msg").textContent = msg; save(); list(); }

for (const field of ["domain", "relation"]) for (const [v, t] of Object.entries(WORD)) {
  const l = el("label"), i = el("input"); i.type = "radio"; i.name = field; i.value = v;
  i.onchange = () => { ans()[field] = v; changed(); };
  l.append(i, " " + t); $(field).append(l);
}
for (const id of D.relations) {
  const l = el("label"), i = el("input"); i.type = "checkbox"; i.value = id;
  i.onchange = () => { ans().ids = [...$("ids").querySelectorAll("input:checked")].map(x => x.value); changed(); };
  l.append(i, " " + id); $("ids").append(l);
}
for (const f of ["domain_rationale", "relation_rationale", "pending_reason"]) $(f).oninput = e => { ans()[f] = e.target.value; changed(); };
$("rules").textContent = D.rules.trim();

function list() {
  const nav = $("list"), top = nav.scrollTop;
  nav.replaceChildren();
  for (const a of D.articles.filter(keep)) {
    const x = S.answers[a.n];
    const b = el("button", String(a.n).padStart(2, "0") + " " + a.title);
    b.setAttribute("aria-current", a === cur);
    if (a.split.length) b.append(el("span", "lệch", "tag split"));
    if (R) b.append(el("span", "mục " + a.issue.group, "tag"));
    if (settled(x)) b.append(el("span", R ? "đã xem lại" : "đã chốt", "tag done"));
    else if (R && !x.done) b.append(el("span", "chưa chốt lại", "tag split"));
    if (!["DRAFT", "UNREVIEWED", null].includes(a.status)) b.append(el("span", "đã nhập", "tag done"));
    b.onclick = () => show(a);
    nav.append(b);
  }
  nav.scrollTop = top;
  $("count").textContent = (R ? "Đã xem lại " : "Đã chốt ") +
    D.articles.filter(a => settled(S.answers[a.n])).length + "/" + D.articles.length;
}
function quotes() {
  $("quotes").replaceChildren(...ans().quotes.map((q, i) => {
    const row = el("div", undefined, "quote"), x = el("button", "Xoá");
    x.onclick = () => { ans().quotes.splice(i, 1); quotes(); changed(); };
    row.append(el("span", q), x); return row;
  }));
}
function aiPanel() {
  if (D.blind) return;
  const box = $("ai"); box.replaceChildren();
  if (!ans().read) { box.append(el("p", "Đánh dấu đã đọc toàn bài để xem.")); return; }
  ans().ai_opened = true; save();  // verdicts are visible in the summaries
  for (const o of cur.opinions) {
    const d = el("details"), ul = el("ul");
    d.append(el("summary", o.name + " — câu 1: " + WORD[o.domain] + " · câu 2: " + WORD[o.relation]));
    ul.append(...o.lines.map(t => el("li", t))); d.append(ul); box.append(d);
  }
  const b = el("button", "Điền phiếu theo đề xuất Claude (rồi tự kiểm và sửa)");
  b.onclick = () => {
    const f = cur.fill, a = ans();
    Object.assign(a, {domain:f.domain, relation:f.relation, ids:[...f.ids], quotes:[...f.quotes],
      domain_rationale:f.domain_rationale, relation_rationale:f.relation_rationale,
      pending_reason:f.pending_reason, filled_from:"claude", ai_opened:true, done:false});
    save(); show(cur);
  };
  if (!R) box.append(b);  // second pass: the reviewer re-decides, no autofill
}
function note() {
  if (!R) return;
  const p = R.previous[cur.n];
  $("note").hidden = false;
  $("note_group").textContent = "Mục " + cur.issue.group + " — " + R.groups[cur.issue.group];
  $("note_text").textContent = "Claude (AI, không phải đáp án): " + cur.issue.text;
  $("note_prev").textContent = "Phiếu cũ của bạn — câu 1: " + WORD[p.domain] + " · câu 2: " + (WORD[p.relation] || "chưa trả lời") +
    " · quan hệ: " + (p.ids.join(", ") || "không có");
}
function show(a) {
  clock(); save(); cur = a; const x = ans();
  $("meta").textContent = "Bài " + a.n + "/" + (D.total || D.articles.length) + " · " + a.meta + " · sha " + a.sha.slice(0, 8) +
    (a.split.length ? " · Hai AI lệch ở: " + a.split.map(k => k === "domain" ? "câu 1" : "câu 2").join(", ") : "");
  $("body").textContent = a.body;
  $("read").checked = x.read; $("done").disabled = !x.read;
  for (const f of ["domain", "relation"]) for (const i of $(f).querySelectorAll("input")) i.checked = x[f] === i.value;
  for (const i of $("ids").querySelectorAll("input")) i.checked = x.ids.includes(i.value);
  for (const f of ["domain_rationale", "relation_rationale", "pending_reason"]) $(f).value = x[f] || "";
  $("msg").textContent = ""; quotes(); note(); aiPanel(); list();
  document.querySelector("article").scrollTop = 0; document.querySelector("aside").scrollTop = 0;
}
function problem(x) {
  if (!x.domain) return "Chưa trả lời câu 1.";
  if (x.domain !== "pending" && !x.relation) return "Chưa trả lời câu 2.";
  if (x.domain === "pending" || x.relation === "pending") return (x.pending_reason || "").trim() ? "" : "PENDING cần lý do.";
  if (!(x.domain_rationale || "").trim() || !(x.relation_rationale || "").trim()) return "Cần lý do cho cả hai câu.";
  if ((x.relation === "yes") !== (x.ids.length > 0)) return "Câu 2 'Có' phải chọn quan hệ; 'Không' thì bỏ chọn hết.";
  return x.quotes.length ? "" : "Cần ít nhất 1 đoạn trích.";
}
$("read").onchange = e => { ans().read = e.target.checked; $("done").disabled = !e.target.checked; changed(); aiPanel(); };
$("addq").onclick = () => {
  const sel = getSelection(), q = sel.toString().trim();
  if (!q || !$("body").contains(sel.anchorNode) || !$("body").contains(sel.focusNode)) return $("msg").textContent = "Hãy bôi đen một đoạn trong bài trước.";
  const first = cur.body.indexOf(q);
  if (first < 0) return $("msg").textContent = "Không khớp nguyên văn; chỉ chọn trong một đoạn.";
  if (cur.body.indexOf(q, first + 1) >= 0) return $("msg").textContent = "Đoạn này xuất hiện nhiều lần; bôi dài thêm vài chữ.";
  if (!ans().quotes.includes(q)) ans().quotes.push(q);
  quotes(); changed("Đã thêm trích dẫn.");
};
$("done").onclick = () => {
  clock(); const x = ans(), why = problem(x);
  if (why) return $("msg").textContent = why;
  if (R) x.rechecked = true;
  x.done = true; x.saved_at = new Date().toISOString().replace(/\.\d+Z$/, "Z"); x.seconds = Math.round(x.seconds);
  save(); list(); $("msg").textContent = "Đã chốt bài " + cur.n + ".";
};
$("next").onclick = () => {
  const i = D.articles.indexOf(cur) + 1;
  show([...D.articles.slice(i), ...D.articles.slice(0, i)].find(keep) || cur);
};
$("filter").onchange = list;
$("restore").onclick = () => {
  if (!confirm("Bỏ các sửa của bài này và lấy lại câu trả lời cũ?")) return;
  clock();
  S.answers[cur.n] = {...structuredClone(R.previous[cur.n]), seconds:ans().seconds};
  save(); show(cur);
};
if (D.blind) {
  $("ai_section").hidden = true;
  const sp = $("filter").querySelector("[value=split]");
  if (sp) sp.remove();
  const title = "Review mù lô " + (D.batch || 1) + " (" + D.articles.length + " bài) — Stage 4.6";
  document.title = title; document.querySelector("header b").textContent = title;
  $("read_hint").textContent = "(mở nút chốt)";
}
if (R) {
  const title = "Xem lại " + D.articles.length + " bài đang xung đột — Stage 4.6";
  document.title = title; document.querySelector("header b").textContent = title;
  $("filter").querySelector("[value=todo]").textContent = "Chưa xem lại";
  for (const [g, t] of Object.entries(R.groups)) $("filter").add(new Option("Mục " + g + ": " + t, "g" + g));
}
$("reviewer").value = S.reviewer;
$("reviewer").oninput = e => { S.reviewer = e.target.value; save(); };
$("export").onclick = () => {
  clock(); save();
  const out = {schema:D.schema, ...(R ? {review_of:R.of} : {}), ...S};
  const url = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], {type:"application/json"}));
  const a = el("a"); a.href = url; a.download = D.blind ? ("phan_xu_s46_blind_batch_" + String(D.batch || 1).padStart(3, "0") + ".json") : (R ? "phan_xu_s46_v2.json" : "phan_xu_s46.json"); a.click(); URL.revokeObjectURL(url);
  const open = Object.keys(S.answers).filter(n => !S.answers[n].done);
  if (R && open.length) $("msg").textContent = "Đã xuất. Lưu ý: bài " + open.join(", ") + " chưa chốt nên lệnh nhập sẽ bỏ qua.";
};
$("load").onchange = async e => {
  try {
    const x = JSON.parse(await e.target.files[0].text());
    if (x.schema !== D.schema) throw new Error("sai định dạng");
    if (!confirm("Thay toàn bộ phiếu đang có trong trình duyệt bằng tệp này?")) return;
    S = {reviewer:x.reviewer, answers:x.answers}; $("reviewer").value = S.reviewer; save(); show(cur);
  } catch (err) { $("msg").textContent = "Không nạp được: " + err.message; }
};
$("load").parentElement.tabIndex = 0;
$("load").parentElement.onkeydown = e => { if (e.key === "Enter") $("load").click(); };
setInterval(() => { clock(); save(); }, 10000);
show(cur);
</script></body></html>
"""


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["build", "review", "import", "selftest"])
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--mode", choices=["calibration", "queue"], default="calibration")
    parser.add_argument("--blind", action="store_true")
    parser.add_argument("--queue", type=Path)
    parser.add_argument("--template", type=Path, default=TEMPLATE)
    parser.add_argument("--workspace", type=Path, default=WORKSPACE)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--chunk-size", type=int, default=50)
    args = parser.parse_args()
    if args.command == "build":
        if args.mode == "queue":
            if not args.blind:
                parser.error("--mode queue bắt buộc kèm --blind để đảm bảo không nhúng ý kiến AI")
            if not args.queue:
                parser.error("--mode queue cần --queue PATH")
            build_queue_blind(args.queue, workspace=args.workspace, out_dir=args.out_dir, chunk_size=args.chunk_size)
        else:
            build()
    elif args.command == "selftest":
        selftest()
    elif not args.file:
        parser.error(f"{args.command} cần đường dẫn tệp JSON")
    elif args.command == "review":
        build(args.file)
    else:
        import_answers(args.file, args.apply, template=args.template, workspace=args.workspace)


if __name__ == "__main__":
    main()
