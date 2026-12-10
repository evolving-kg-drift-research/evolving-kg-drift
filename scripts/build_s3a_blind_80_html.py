"""Generate a truly blind, standalone offline HTML annotation tool (with full article text) + ZIP pack.

Strict blindness: ONLY sample_id, article_id, subject, object, evidence_quote, publication_day, and
full_body are embedded. Model/rule predictions (event_stage_raw, event_stage_normalized,
stage_norm_reason) are NEVER embedded.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

INPUT_JSONL = Path("outputs/m1_prod_dryrun_20261210/s3a_developed_by_blind_validation_80.jsonl")
S46_DATES_JSONL = Path("outputs/m1_s46_production_20261209/stage46_include_3126_with_dates.jsonl")
BODY_WS_DIR = Path("outputs/m1_s45_expansion_full_20261208/workspace")
OUTPUT_HTML = Path("outputs/m1_prod_dryrun_20261210/s3a_blind_80_review.html")
OUTPUT_ZIP = Path("outputs/m1_prod_dryrun_20261210/s3a_blind_80_review_pack.zip")

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Chấm mù 3A-2 (Toàn văn) — developed_by (n = 80)</title>
<style>
  :root { --bg: #0f172a; --card: #1e293b; --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8;
          --border: #334155; --hl-bg: #fde047; --hl-fg: #0f172a; }
  body { font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text);
         margin: 0; padding: 20px; display: flex; justify-content: center; }
  .wrap { width: 100%; max-width: 960px; }
  h1 { font-size: 1.3rem; margin: 0 0 6px; }
  .sub { color: var(--muted); font-size: 0.88rem; margin-bottom: 14px; }
  .bar-bg { background: var(--border); height: 10px; border-radius: 6px; overflow: hidden; margin-bottom: 14px; }
  .bar-fg { background: var(--accent); height: 100%; width: 0%; transition: width .2s; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 20px; }
  .meta { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; color: var(--muted);
          font-size: 0.84rem; margin-bottom: 12px; }
  .triple { font-size: 1.12rem; font-weight: 600; margin-bottom: 14px; padding: 12px 14px;
            background: rgba(56, 189, 248, 0.1); border-left: 4px solid var(--accent); border-radius: 6px; }
  .rel { color: var(--accent); font-family: monospace; margin: 0 8px; }
  .section-lbl { font-size: 0.8rem; text-transform: uppercase; letter-spacing: .04em; color: var(--muted);
                 margin: 0 0 6px; display: flex; justify-content: space-between; align-items: center; }
  .quote { font-size: 1.02rem; line-height: 1.6; background: #0b1220; padding: 14px; border-radius: 8px;
           border: 1px solid var(--border); margin-bottom: 14px; white-space: pre-wrap; }
  .full-body { font-size: 0.94rem; line-height: 1.7; background: #0b1220; padding: 16px; border-radius: 8px;
               border: 1px solid var(--border); margin-bottom: 18px; max-height: 320px; overflow-y: auto;
               white-space: pre-wrap; color: #cbd5e1; }
  .full-body.collapsed { display: none; }
  mark.hl { background: var(--hl-bg); color: var(--hl-fg); padding: 1px 3px; border-radius: 3px; font-weight: 600; }
  .btns { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px; }
  button { cursor: pointer; border: 2px solid transparent; border-radius: 8px; padding: 11px 10px;
           font-size: 0.94rem; font-weight: 600; color: #fff; transition: transform .08s; }
  button:active { transform: scale(0.98); }
  .b-comp { background: #15803d; } .b-ong { background: #b45309; } .b-unc { background: #475569; }
  .selected { border-color: #fff; box-shadow: 0 0 0 2px var(--accent); }
  .nav { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
  .nav button, .toggle-btn { background: var(--border); padding: 8px 14px; font-size: 0.86rem; }
  .export-btn { background: #0284c7 !important; }
  .hint { color: var(--muted); font-size: 0.8rem; margin-top: 12px; line-height: 1.5; }
  kbd { background: var(--border); padding: 2px 6px; border-radius: 4px; font-size: 0.78rem; }
</style>
</head>
<body>
<div class="wrap">
  <h1>Chấm mù kiểm chứng quy tắc 3A-2 (<code>developed_by</code>, n = 80 — Kèm toàn văn bài báo)</h1>
  <div class="sub">Trạng thái: <b>BLIND TUYỆT ĐỐI</b> (đã ẩn hoàn toàn nhãn/lý do hệ thống &amp; xáo trộn thứ tự xác định). Tự lưu vào trình duyệt (localStorage).</div>
  <div class="bar-bg"><div class="bar-fg" id="bar"></div></div>
  <div class="card">
    <div class="meta">
      <span id="counter">Mẫu 1 / 80</span>
      <span id="pubDay"></span>
      <span id="sampleId"></span>
      <span id="doneCount">Đã chấm: 0 / 80</span>
    </div>
    <div class="triple">
      <span id="subj"></span><span class="rel">--developed_by--&gt;</span><span id="obj"></span>
    </div>
    <div class="section-lbl"><span>Câu trích dẫn (Evidence Quote)</span></div>
    <div class="quote" id="quote"></div>
    <div class="section-lbl">
      <span>Toàn văn bài báo (tự động đánh dấu &amp; cuộn tới trích dẫn)</span>
      <button class="toggle-btn" id="toggleBodyBtn" onclick="toggleBody()">Ẩn/Hiện toàn văn [F]</button>
    </div>
    <div class="full-body" id="fullBody"></div>
    <div class="btns">
      <button class="b-comp" id="btn-COMPLETED" onclick="setLabel('COMPLETED')">[1] COMPLETED<br><small>Đã ra mắt / thương mại</small></button>
      <button class="b-ong" id="btn-ONGOING" onclick="setLabel('ONGOING')">[2] ONGOING<br><small>Đang R&amp;D / chưa ra mắt</small></button>
      <button class="b-unc" id="btn-UNCERTAIN" onclick="setLabel('UNCERTAIN')">[3] UNCERTAIN<br><small>Không đủ ngữ cảnh</small></button>
    </div>
    <div class="nav">
      <div>
        <button onclick="move(-1)">&larr; Trước</button>
        <button onclick="move(1)">Tiếp &rarr;</button>
        <button onclick="jumpNextUnlabeled()">Tới mẫu chưa chấm</button>
      </div>
      <button class="export-btn" onclick="exportJsonl()">Tải xuống JSONL kết quả</button>
    </div>
    <div class="hint">
      Phím tắt: <kbd>1</kbd> COMPLETED &middot; <kbd>2</kbd> ONGOING &middot; <kbd>3</kbd> UNCERTAIN &middot; <kbd>F</kbd> ẩn/hiện toàn văn &middot; <kbd>&larr;</kbd>/<kbd>&rarr;</kbd> chuyển mẫu.<br>
      <b>COMPLETED:</b> sản phẩm/mô hình đã ra mắt, đang bán, đã phát hành, đang vận hành. <b>ONGOING:</b> đang nghiên cứu, đang thử nghiệm nội bộ, dự kiến/sắp ra mắt, tin đồn/nguyên mẫu.
    </div>
  </div>
</div>
<script>
const ITEMS = __ITEMS_JSON__;
const STORAGE_KEY = "s3a_blind_80_labels_v1";
let labels = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
let idx = 0;

function save() { localStorage.setItem(STORAGE_KEY, JSON.stringify(labels)); }

function escHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderFullBody(body, quote) {
  const el = document.getElementById("fullBody");
  const pos = quote ? body.indexOf(quote) : -1;
  if (pos >= 0) {
    const before = escHtml(body.slice(0, pos));
    const mid = escHtml(body.slice(pos, pos + quote.length));
    const after = escHtml(body.slice(pos + quote.length));
    el.innerHTML = before + '<mark class="hl" id="hlMark">' + mid + '</mark>' + after;
    const mark = document.getElementById("hlMark");
    if (mark) mark.scrollIntoView({ block: "center", behavior: "instant" });
  } else {
    el.textContent = body;
    el.scrollTop = 0;
  }
}

function toggleBody() {
  document.getElementById("fullBody").classList.toggle("collapsed");
}

function render() {
  const it = ITEMS[idx];
  const done = Object.keys(labels).length;
  document.getElementById("counter").textContent = `Mẫu ${idx + 1} / ${ITEMS.length}`;
  document.getElementById("pubDay").textContent = it.publication_day ? `Ngày đăng: ${it.publication_day}` : "";
  document.getElementById("sampleId").textContent = it.sample_id;
  document.getElementById("doneCount").textContent = `Đã chấm: ${done} / ${ITEMS.length}`;
  document.getElementById("bar").style.width = `${(done / ITEMS.length) * 100}%`;
  document.getElementById("subj").textContent = it.subject;
  document.getElementById("obj").textContent = it.object;
  document.getElementById("quote").textContent = it.evidence_quote;
  renderFullBody(it.full_body, it.evidence_quote);
  for (const lbl of ["COMPLETED", "ONGOING", "UNCERTAIN"]) {
    const el = document.getElementById("btn-" + lbl);
    el.classList.toggle("selected", labels[it.sample_id] === lbl);
  }
}

function setLabel(lbl) {
  labels[ITEMS[idx].sample_id] = lbl;
  save();
  render();
  if (idx < ITEMS.length - 1) { idx++; render(); }
}

function move(delta) {
  idx = Math.max(0, Math.min(ITEMS.length - 1, idx + delta));
  render();
}

function jumpNextUnlabeled() {
  for (let i = 0; i < ITEMS.length; i++) {
    const j = (idx + 1 + i) % ITEMS.length;
    if (!labels[ITEMS[j].sample_id]) { idx = j; render(); return; }
  }
  alert("Đã chấm đủ 80/80 mẫu!");
}

function exportJsonl() {
  const lines = ITEMS.map(it => JSON.stringify({
    sample_id: it.sample_id,
    article_id: it.article_id,
    human_label: labels[it.sample_id] || null
  }));
  const blob = new Blob([lines.join("\\n") + "\\n"], { type: "application/x-ndjson" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "s3a_blind_80_human_labels.jsonl";
  a.click();
}

document.addEventListener("keydown", (e) => {
  if (e.key === "1") setLabel("COMPLETED");
  else if (e.key === "2") setLabel("ONGOING");
  else if (e.key === "3") setLabel("UNCERTAIN");
  else if (e.key === "f" || e.key === "F") toggleBody();
  else if (e.key === "ArrowLeft") move(-1);
  else if (e.key === "ArrowRight") move(1);
});

render();
</script>
</body>
</html>
"""


def main() -> None:
    for req in (INPUT_JSONL, S46_DATES_JSONL):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required file: {req}")
    if not BODY_WS_DIR.is_dir():
        raise FileNotFoundError(f"Missing body workspace dir: {BODY_WS_DIR}")

    meta_by_bvid: dict[str, dict[str, str]] = {}
    with S46_DATES_JSONL.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            bvid = str(obj.get("body_variant_id") or "")
            if bvid:
                meta_by_bvid[bvid] = {
                    "body_file": str(obj.get("body_file") or ""),
                    "publication_day": str(obj.get("publication_day") or "")[:10],
                }

    items = []
    with INPUT_JSONL.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            aid = str(obj["article_id"])
            meta = meta_by_bvid.get(aid)
            if not meta or not meta["body_file"]:
                raise FileNotFoundError(f"Missing body_file metadata for {aid}")
            body_path = BODY_WS_DIR / meta["body_file"]
            if not body_path.is_file():
                raise FileNotFoundError(f"Missing full article body file: {body_path}")
            full_body = body_path.read_text(encoding="utf-8")
            if not full_body.strip():
                raise ValueError(f"Empty full_body for {aid}")
            # Strictly strip all system prediction/reason fields for true blindness
            items.append({
                "sample_id": str(obj["sample_id"]),
                "article_id": aid,
                "publication_day": meta["publication_day"],
                "subject": str(obj["subject"]),
                "object": str(obj["object"]),
                "evidence_quote": str(obj["evidence_quote"]),
                "full_body": full_body,
            })

    items.sort(key=lambda r: hashlib.sha256(f"s3a-blind-ui-v1|{r['sample_id']}".encode("utf-8")).hexdigest())
    html = HTML_TEMPLATE.replace("__ITEMS_JSON__", json.dumps(items, ensure_ascii=False))
    for forbidden in (
        "stage_norm_reason",
        "event_stage_normalized",
        "NORMALIZED_ONGOING_TO_COMPLETED",
        "RD_LEXICON_MATCH",
    ):
        assert forbidden not in html, f"Blindness leak detected: {forbidden}"

    OUTPUT_HTML.write_text(html, encoding="utf-8")
    with zipfile.ZipFile(OUTPUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(OUTPUT_HTML, arcname=OUTPUT_HTML.name)

    print(
        f"BLIND_FULLBODY_OK items={len(items)} html_kb={OUTPUT_HTML.stat().st_size // 1024} "
        f"zip_kb={OUTPUT_ZIP.stat().st_size // 1024} zip={OUTPUT_ZIP}"
    )


if __name__ == "__main__":
    main()
