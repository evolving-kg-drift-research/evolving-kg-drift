"""Build an offline interactive HTML sheet for Gold-50 Ontology 1.1 -> 2.0 migration.

Embeds:
- Full text of all 50 Gold articles (G01..G50) from the locked X1 pilot manifest
- All 64 MANUAL_RELABEL rows (is_CEO_of, released_by, integrated_into)
- Read-only reference of the 104 AUTO_EXACT_1_TO_1 / AUTO_NO_FACT rows
- Interactive form for developed_by full-text reread across all 50 articles
- Auto-save to localStorage, JSON resume import, and single-file JSON export.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
X1_DIR = REPO_ROOT / "outputs" / "x1_reextraction_pilot" / "20261118T054022Z_c4f94cf0"
MANIFEST_PATH = X1_DIR / "sample_manifest.json"
MIGRATION_DIR = REPO_ROOT / "outputs" / "s49_gold_v20_migration"
MANUAL_CSV = MIGRATION_DIR / "gold_v20_manual_relabel_queue.csv"
AUTO_CSV = MIGRATION_DIR / "gold_v20_auto_exact_1to1.csv"
OUT_PACK_DIR = REPO_ROOT / "outputs" / "review_packs_20261209_gold50_v20"
OUT_HTML_DIR = OUT_PACK_DIR / "03_gold50_ontology_v20_interactive"

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phiếu Chấm Gold-50 Ontology 2.0 Migration</title>
<style>
  :root { --bg:#f8fafc; --card:#fff; --ink:#0f172a; --muted:#475569; --line:#cbd5e1; --pri:#2563eb; --ok:#16a34a; --warn:#d97706; --err:#dc2626; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--ink); }
  header { position:sticky; top:0; z-index:10; background:#0f172a; color:#fff; padding:10px 16px; display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:space-between; }
  header .title { font-weight:700; font-size:15px; }
  header .controls { display:flex; flex-wrap:wrap; gap:8px; align-items:center; font-size:13px; }
  header input, header select, header button { padding:5px 9px; border-radius:6px; border:1px solid #475569; font-size:13px; }
  header button { background:var(--pri); color:#fff; border:none; cursor:pointer; font-weight:600; }
  header button.sec { background:#334155; }
  header button:hover { opacity:0.92; }
  .bar { background:#e2e8f0; padding:8px 16px; display:flex; flex-wrap:wrap; gap:12px; align-items:center; justify-content:space-between; font-size:13px; border-bottom:1px solid var(--line); }
  .pill { display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; }
  .pill.ok { background:#dcfce7; color:#166534; }
  .pill.warn { background:#fef3c7; color:#92400e; }
  .main { display:grid; grid-template-columns: 1.05fr 0.95fr; gap:14px; padding:14px 16px; max-width:1600px; margin:0 auto; }
  @media (max-width: 980px) { .main { grid-template-columns:1fr; } }
  .panel { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; }
  .meta { font-size:12px; color:var(--muted); margin-bottom:10px; display:flex; flex-wrap:wrap; gap:10px; }
  .body-text { white-space:pre-wrap; line-height:1.6; font-size:14.5px; max-height:68vh; overflow-y:auto; padding:10px 12px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; }
  h3 { margin:0 0 8px 0; font-size:15px; }
  .relabel-card { border:1px solid var(--line); border-left:4px solid var(--pri); border-radius:8px; padding:10px 12px; margin-bottom:10px; background:#f8fafc; }
  .relabel-card.done { border-left-color:var(--ok); background:#f0fdf4; }
  .triple { font-weight:700; font-size:14px; margin-bottom:4px; }
  .ev { font-size:12.5px; color:var(--muted); background:#fff; padding:6px 8px; border-radius:6px; border:1px solid #e2e8f0; margin-bottom:8px; }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
  label { display:block; font-size:12px; font-weight:600; color:#334155; margin-bottom:2px; }
  input[type=text], select, textarea { width:100%; padding:6px 8px; border:1px solid var(--line); border-radius:6px; font-size:13px; background:#fff; }
  .dev-card { border:1px solid var(--line); border-radius:8px; padding:10px; margin-top:8px; background:#fff; }
  .btn { padding:6px 10px; border-radius:6px; border:1px solid var(--line); background:#fff; cursor:pointer; font-size:13px; font-weight:600; }
  .btn.pri { background:var(--pri); color:#fff; border-color:var(--pri); }
  .btn.del { color:var(--err); border-color:#fecaca; background:#fef2f2; }
  .status-ok { color:var(--ok); font-size:12px; font-weight:600; }
  .status-err { color:var(--err); font-size:12px; font-weight:600; }
  details { margin-top:10px; font-size:13px; }
  details summary { cursor:pointer; font-weight:600; color:var(--muted); }
  .auto-row { font-size:12px; padding:4px 6px; border-bottom:1px dashed #e2e8f0; }
  .nav-row { display:flex; gap:8px; align-items:center; }
</style>
</head>
<body>
<header>
  <div class="title">Gold-50 Ontology 2.0 Migration — Phiếu Chấm Offline</div>
  <div class="controls">
    <span>Reviewer:</span>
    <input id="reviewerId" type="text" value="R01" style="width:70px">
    <select id="filterMode">
      <option value="all">Tất cả (50)</option>
      <option value="todo">Chưa xong</option>
      <option value="has_relabel">Có dòng Relabel</option>
    </select>
    <button class="sec" onclick="document.getElementById('importFile').click()">Nhập JSON làm tiếp</button>
    <input id="importFile" type="file" accept=".json" style="display:none" onchange="importJson(event)">
    <button onclick="exportJson()">Tải JSON kết quả</button>
  </div>
</header>

<div class="bar">
  <div id="progressText">Đang tải...</div>
  <div class="nav-row">
    <button class="btn" onclick="step(-1)">← Bài trước</button>
    <select id="jumpSelect" onchange="jumpTo(this.value)"></select>
    <button class="btn" onclick="step(1)">Bài sau →</button>
  </div>
</div>

<div class="main">
  <div class="panel">
    <div id="articleHeader"></div>
    <div class="meta" id="articleMeta"></div>
    <div class="body-text" id="articleBody"></div>
    <details id="autoBox">
      <summary id="autoSummary">Các quan hệ đã tự động migrate (tham khảo)</summary>
      <div id="autoList"></div>
    </details>
  </div>
  <div class="panel">
    <h3>Phần 1 — Phân loại lại các dòng MANUAL_RELABEL</h3>
    <div id="relabelList"></div>
    <hr style="border:none;border-top:1px solid #e2e8f0;margin:14px 0">
    <h3>Phần 2 — Rà soát toàn văn để tìm quan hệ mới <code>developed_by</code></h3>
    <p style="font-size:12.5px;color:#475569;margin:0 0 8px 0">
      <code>developed_by</code>: (AI_Model / Product / Software) → (Organization). Ví dụ: <i>ChatGPT developed_by OpenAI</i>.
      Phân biệt với <code>released_by</code> (phát hành/công bố). Nếu bài có nhắc tổ chức phát triển/tạo ra mô hình hay sản phẩm, hãy thêm bên dưới.
    </p>
    <label style="display:flex;align-items:center;gap:8px;font-size:13.5px;margin-bottom:8px;cursor:pointer">
      <input type="checkbox" id="devReviewedChk" onchange="toggleDevReviewed(this.checked)">
      <span>Tôi đã đọc toàn văn bài này để rà soát <code>developed_by</code></span>
    </label>
    <div id="devClaimsList"></div>
    <button class="btn pri" style="margin-top:8px" onclick="addDevClaim()">+ Thêm cặp developed_by</button>
  </div>
</div>

<script>
const DATA = __PAYLOAD_JSON__;
const STORAGE_KEY = "gold50_v20_migration_state_v1";

let state = { reviewer_id: "R01", relabel: {}, dev: {} };
let filteredIndices = DATA.articles.map((_, i) => i);
let curPos = 0;

function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object") {
        state.reviewer_id = parsed.reviewer_id || "R01";
        state.relabel = parsed.relabel || {};
        state.dev = parsed.dev || {};
      }
    }
  } catch (e) {}
  document.getElementById("reviewerId").value = state.reviewer_id;
}

function saveState() {
  state.reviewer_id = (document.getElementById("reviewerId").value || "R01").trim() || "R01";
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) {}
  updateProgress();
}

function isRelabelDone(row) {
  const s = state.relabel[row.row_id] || {};
  if (!s.relabel_decision) return false;
  if (row.relation === "is_CEO_of") {
    if (s.relabel_decision === "DROP_NOT_V20") return true;
    return Boolean(s.v2_role_qualifier && (s.v2_tenure_cycle_id || "").trim());
  }
  if (row.relation === "released_by") {
    if (s.relabel_decision === "DROP_NOT_V20" || s.relabel_decision === "MOVE_TO_DEVELOPED_BY") return true;
    return Boolean(s.v2_event_stage && s.v2_org_role && (s.v2_release_edition_key || "").trim());
  }
  if (row.relation === "integrated_into") {
    return true;
  }
  return false;
}

function isArticleDone(art) {
  const relOk = art.manual_rows.every(isRelabelDone);
  const d = state.dev[art.article_id] || {};
  if (!d.developed_by_reviewed) return false;
  const claims = d.developed_by_claims || [];
  const claimsOk = claims.every(c => (c.subject || "").trim() && (c.object || "").trim() && c.event_stage && (c.evidence_text || "").trim() && art.body_text.includes(c.evidence_text.trim()));
  return relOk && claimsOk;
}

function updateProgress() {
  const doneArt = DATA.articles.filter(isArticleDone).length;
  let totalRel = 0, doneRel = 0;
  DATA.articles.forEach(a => {
    totalRel += a.manual_rows.length;
    doneRel += a.manual_rows.filter(isRelabelDone).length;
  });
  document.getElementById("progressText").innerHTML =
    `<span class="pill ${doneArt === DATA.articles.length ? 'ok' : 'warn'}">Bài hoàn tất: ${doneArt}/${DATA.articles.length}</span> ` +
    `<span class="pill ${doneRel === totalRel ? 'ok' : 'warn'}">Dòng Relabel: ${doneRel}/${totalRel}</span>`;
  rebuildJump();
}

function applyFilter() {
  const mode = document.getElementById("filterMode").value;
  filteredIndices = DATA.articles.map((a, i) => ({ a, i })).filter(({ a }) => {
    if (mode === "todo") return !isArticleDone(a);
    if (mode === "has_relabel") return a.manual_rows.length > 0;
    return true;
  }).map(x => x.i);
  if (filteredIndices.length === 0) filteredIndices = DATA.articles.map((_, i) => i);
  curPos = 0;
  render();
}

function rebuildJump() {
  const sel = document.getElementById("jumpSelect");
  const curArtIdx = filteredIndices[curPos];
  sel.innerHTML = "";
  filteredIndices.forEach((artIdx, pos) => {
    const a = DATA.articles[artIdx];
    const opt = document.createElement("option");
    opt.value = pos;
    const mark = isArticleDone(a) ? "✓ " : "○ ";
    opt.textContent = `${mark}${a.code} (${a.manual_rows.length} relabel)`;
    if (artIdx === curArtIdx) opt.selected = true;
    sel.appendChild(opt);
  });
}

function jumpTo(pos) { curPos = Number(pos); render(); }
function step(delta) {
  curPos = Math.max(0, Math.min(filteredIndices.length - 1, curPos + delta));
  render();
}

function setRelField(rowId, field, value) {
  if (!state.relabel[rowId]) state.relabel[rowId] = {};
  state.relabel[rowId][field] = value;
  saveState();
  renderRelabelList(DATA.articles[filteredIndices[curPos]]);
}

function toggleDevReviewed(checked) {
  const art = DATA.articles[filteredIndices[curPos]];
  if (!state.dev[art.article_id]) state.dev[art.article_id] = { developed_by_reviewed: false, developed_by_claims: [] };
  state.dev[art.article_id].developed_by_reviewed = checked;
  saveState();
}

function addDevClaim() {
  const art = DATA.articles[filteredIndices[curPos]];
  if (!state.dev[art.article_id]) state.dev[art.article_id] = { developed_by_reviewed: false, developed_by_claims: [] };
  state.dev[art.article_id].developed_by_claims.push({ subject: "", object: "", event_stage: "COMPLETED", evidence_text: "" });
  saveState();
  renderDevClaims(art);
}

function updateDevClaim(idx, field, value) {
  const art = DATA.articles[filteredIndices[curPos]];
  state.dev[art.article_id].developed_by_claims[idx][field] = value;
  saveState();
  if (field === "evidence_text") renderDevClaims(art);
}

function removeDevClaim(idx) {
  const art = DATA.articles[filteredIndices[curPos]];
  state.dev[art.article_id].developed_by_claims.splice(idx, 1);
  saveState();
  renderDevClaims(art);
}

function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

function renderRelabelList(art) {
  const box = document.getElementById("relabelList");
  if (art.manual_rows.length === 0) {
    box.innerHTML = `<div style="font-size:13px;color:#64748b">Bài này không có dòng MANUAL_RELABEL nào. Chỉ cần rà soát Phần 2 bên dưới.</div>`;
    return;
  }
  box.innerHTML = art.manual_rows.map((r, idx) => {
    const s = state.relabel[r.row_id] || {};
    const done = isRelabelDone(r);
    let fieldsHtml = "";
    if (r.relation === "is_CEO_of") {
      fieldsHtml = `
        <div class="grid2">
          <div>
            <label>Quyết định (relabel_decision)</label>
            <select onchange="setRelField('${r.row_id}','relabel_decision',this.value)">
              <option value="">-- Chọn --</option>
              <option value="KEEP_V20" ${s.relabel_decision==='KEEP_V20'?'selected':''}>KEEP_V20 (Giữ & điền thuộc tính)</option>
              <option value="DROP_NOT_V20" ${s.relabel_decision==='DROP_NOT_V20'?'selected':''}>DROP_NOT_V20 (Loại)</option>
            </select>
          </div>
          <div>
            <label>v2_role_qualifier</label>
            <select onchange="setRelField('${r.row_id}','v2_role_qualifier',this.value)">
              <option value="">-- Chọn --</option>
              <option value="REGULAR" ${s.v2_role_qualifier==='REGULAR'?'selected':''}>REGULAR (CEO chính thức)</option>
              <option value="CO_CEO" ${s.v2_role_qualifier==='CO_CEO'?'selected':''}>CO_CEO (Đồng CEO)</option>
              <option value="INTERIM" ${s.v2_role_qualifier==='INTERIM'?'selected':''}>INTERIM (CEO tạm quyền)</option>
            </select>
          </div>
        </div>
        <div style="margin-top:6px">
          <label>v2_tenure_cycle_id (nhiệm kỳ, thường là "1")</label>
          <input type="text" value="${esc(s.v2_tenure_cycle_id || '1')}" onchange="setRelField('${r.row_id}','v2_tenure_cycle_id',this.value)">
        </div>`;
    } else if (r.relation === "released_by") {
      fieldsHtml = `
        <div class="grid2">
          <div>
            <label>Quyết định (relabel_decision)</label>
            <select onchange="setRelField('${r.row_id}','relabel_decision',this.value)">
              <option value="">-- Chọn --</option>
              <option value="KEEP_RELEASED_BY" ${s.relabel_decision==='KEEP_RELEASED_BY'?'selected':''}>KEEP_RELEASED_BY (Phát hành/công bố)</option>
              <option value="BOTH_RELEASED_AND_DEVELOPED" ${s.relabel_decision==='BOTH_RELEASED_AND_DEVELOPED'?'selected':''}>BOTH_RELEASED_AND_DEVELOPED (Cả phát hành & phát triển)</option>
              <option value="MOVE_TO_DEVELOPED_BY" ${s.relabel_decision==='MOVE_TO_DEVELOPED_BY'?'selected':''}>MOVE_TO_DEVELOPED_BY (Chuyển sang developed_by)</option>
              <option value="DROP_NOT_V20" ${s.relabel_decision==='DROP_NOT_V20'?'selected':''}>DROP_NOT_V20 (Loại)</option>
            </select>
          </div>
          <div>
            <label>v2_event_stage</label>
            <select onchange="setRelField('${r.row_id}','v2_event_stage',this.value)">
              <option value="">-- Chọn --</option>
              <option value="COMPLETED" ${s.v2_event_stage==='COMPLETED'?'selected':''}>COMPLETED (Đã phát hành/ra mắt)</option>
              <option value="ANNOUNCED" ${s.v2_event_stage==='ANNOUNCED'?'selected':''}>ANNOUNCED (Mới công bố/hứa ra mắt)</option>
            </select>
          </div>
        </div>
        <div class="grid2" style="margin-top:6px">
          <div>
            <label>v2_org_role</label>
            <select onchange="setRelField('${r.row_id}','v2_org_role',this.value)">
              <option value="">-- Chọn --</option>
              <option value="PUBLISHER" ${s.v2_org_role==='PUBLISHER'?'selected':''}>PUBLISHER (Đơn vị phát hành)</option>
              <option value="ANNOUNCER" ${s.v2_org_role==='ANNOUNCER'?'selected':''}>ANNOUNCER (Đơn vị công bố)</option>
            </select>
          </div>
          <div>
            <label>v2_release_edition_key (mặc định "default")</label>
            <input type="text" value="${esc(s.v2_release_edition_key || 'default')}" onchange="setRelField('${r.row_id}','v2_release_edition_key',this.value)">
          </div>
        </div>`;
    } else if (r.relation === "integrated_into") {
      fieldsHtml = `
        <div class="grid2">
          <div>
            <label>Quyết định (relabel_decision)</label>
            <select onchange="setRelField('${r.row_id}','relabel_decision',this.value)">
              <option value="">-- Chọn --</option>
              <option value="KEEP_EFFECTIVE_ASSERTED" ${s.relabel_decision==='KEEP_EFFECTIVE_ASSERTED'?'selected':''}>KEEP_EFFECTIVE_ASSERTED (Đã tích hợp thật, nêu rõ 2 đầu)</option>
              <option value="DROP_PLANNED_OR_MARKETING" ${s.relabel_decision==='DROP_PLANNED_OR_MARKETING'?'selected':''}>DROP_PLANNED_OR_MARKETING (Mới dự kiến/quảng cáo/mơ hồ)</option>
            </select>
          </div>
          <div style="display:flex;align-items:end">
            <label style="display:flex;align-items:center;gap:6px;cursor:pointer">
              <input type="checkbox" ${s.v2_effective_asserted_verified ? 'checked' : ''} onchange="setRelField('${r.row_id}','v2_effective_asserted_verified',this.checked)">
              <span>Xác nhận EFFECTIVE & ASSERTED</span>
            </label>
          </div>
        </div>`;
    }
    return `
      <div class="relabel-card ${done ? 'done' : ''}">
        <div class="triple">#${idx + 1}. ${esc(r.subject)} —[<code>${esc(r.relation)}</code>]→ ${esc(r.object)}</div>
        <div class="ev"><b>Bằng chứng v1.1:</b> ${esc(r.evidence_text)}</div>
        ${fieldsHtml}
      </div>`;
  }).join("");
}

function renderDevClaims(art) {
  const d = state.dev[art.article_id] || { developed_by_reviewed: false, developed_by_claims: [] };
  document.getElementById("devReviewedChk").checked = Boolean(d.developed_by_reviewed);
  const box = document.getElementById("devClaimsList");
  const claims = d.developed_by_claims || [];
  if (claims.length === 0) {
    box.innerHTML = `<div style="font-size:12.5px;color:#64748b">Chưa thêm cặp <code>developed_by</code> nào (nếu bài không có, chỉ cần tích ô xác nhận phía trên).</div>`;
    return;
  }
  box.innerHTML = claims.map((c, idx) => {
    const ev = (c.evidence_text || "").trim();
    const ok = ev && art.body_text.includes(ev);
    return `
      <div class="dev-card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
          <b>Cặp developed_by #${idx + 1}</b>
          <button class="btn del" onclick="removeDevClaim(${idx})">Xóa</button>
        </div>
        <div class="grid2">
          <div><label>Subject (AI_Model / Product / Software)</label><input type="text" value="${esc(c.subject)}" onchange="updateDevClaim(${idx},'subject',this.value)"></div>
          <div><label>Object (Organization)</label><input type="text" value="${esc(c.object)}" onchange="updateDevClaim(${idx},'object',this.value)"></div>
        </div>
        <div style="margin-top:6px">
          <label>event_stage</label>
          <select onchange="updateDevClaim(${idx},'event_stage',this.value)">
            <option value="COMPLETED" ${c.event_stage==='COMPLETED'?'selected':''}>COMPLETED (Đã phát triển/hoàn thiện)</option>
            <option value="ONGOING" ${c.event_stage==='ONGOING'?'selected':''}>ONGOING (Đang phát triển)</option>
          </select>
        </div>
        <div style="margin-top:6px">
          <label>evidence_text (chép nguyên văn 1 câu từ bài báo)</label>
          <textarea rows="2" onchange="updateDevClaim(${idx},'evidence_text',this.value)">${esc(c.evidence_text)}</textarea>
          <div class="${ok ? 'status-ok' : 'status-err'}">${ok ? '✓ Khớp nguyên văn trong bài báo' : '✗ Chưa khớp nguyên văn trong bài báo'}</div>
        </div>
      </div>`;
  }).join("");
}

function render() {
  const art = DATA.articles[filteredIndices[curPos]];
  document.getElementById("articleHeader").innerHTML = `<h3 style="margin-bottom:4px">${esc(art.code)} — ${esc(art.article_id)}</h3>`;
  document.getElementById("articleMeta").innerHTML =
    `<span>Nguồn: <b>${esc(art.source)}</b></span>` +
    `<span>Ngày: <b>${esc(art.published_at || 'N/A')}</b></span>` +
    `<span>Số dòng Relabel: <b>${art.manual_rows.length}</b></span>`;
  document.getElementById("articleBody").textContent = art.body_text;
  document.getElementById("autoSummary").textContent = `Các quan hệ đã tự động migrate (${art.auto_rows.length} dòng — chỉ đọc tham khảo)`;
  document.getElementById("autoList").innerHTML = art.auto_rows.map(r =>
    `<div class="auto-row"><b>${esc(r.subject || '(NO_FACT)')}</b> —[<code>${esc(r.relation || 'NO_FACT')}</code>]→ <b>${esc(r.object || '')}</b></div>`
  ).join("") || `<div class="auto-row">Không có.</div>`;

  // Initialize sensible defaults for text fields so user only needs to pick dropdowns
  art.manual_rows.forEach(r => {
    if (!state.relabel[r.row_id]) state.relabel[r.row_id] = {};
    if (r.relation === "is_CEO_of" && !state.relabel[r.row_id].v2_tenure_cycle_id) state.relabel[r.row_id].v2_tenure_cycle_id = "1";
    if (r.relation === "released_by" && !state.relabel[r.row_id].v2_release_edition_key) state.relabel[r.row_id].v2_release_edition_key = "default";
  });

  renderRelabelList(art);
  renderDevClaims(art);
  updateProgress();
}

function exportJson() {
  saveState();
  const manualOut = [];
  const devOut = [];
  DATA.articles.forEach(a => {
    a.manual_rows.forEach(r => {
      const s = state.relabel[r.row_id] || {};
      manualOut.push({
        row_id: r.row_id,
        article_id: r.article_id,
        subject: r.subject,
        relation: r.relation,
        object: r.object,
        evidence_text: r.evidence_text,
        relabel_decision: s.relabel_decision || "",
        v2_role_qualifier: s.v2_role_qualifier || "",
        v2_tenure_cycle_id: s.v2_tenure_cycle_id || "",
        v2_event_stage: s.v2_event_stage || "",
        v2_org_role: s.v2_org_role || "",
        v2_release_edition_key: s.v2_release_edition_key || "",
        v2_effective_asserted_verified: Boolean(s.v2_effective_asserted_verified),
      });
    });
    const d = state.dev[a.article_id] || { developed_by_reviewed: false, developed_by_claims: [] };
    devOut.push({
      article_id: a.article_id,
      code: a.code,
      full_text_reread_required: true,
      developed_by_reviewed: Boolean(d.developed_by_reviewed),
      developed_by_claims: d.developed_by_claims || [],
      reviewer_id: state.reviewer_id,
    });
  });
  const payload = {
    schema: "s49_gold50_v20_migration_html_v1",
    reviewer_id: state.reviewer_id,
    exported_at_utc: new Date().toISOString(),
    manual_relabel_rows: manualOut,
    developed_by_reread: devOut,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `gold50_v20_migration_${state.reviewer_id}.json`;
  a.click();
  URL.revokeObjectURL(url);
}

function importJson(ev) {
  const file = ev.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const obj = JSON.parse(reader.result);
      if (obj.schema !== "s49_gold50_v20_migration_html_v1") {
        alert("Tệp JSON không đúng schema s49_gold50_v20_migration_html_v1");
        return;
      }
      state.reviewer_id = obj.reviewer_id || state.reviewer_id;
      document.getElementById("reviewerId").value = state.reviewer_id;
      (obj.manual_relabel_rows || []).forEach(r => { state.relabel[r.row_id] = r; });
      (obj.developed_by_reread || []).forEach(d => {
        state.dev[d.article_id] = {
          developed_by_reviewed: Boolean(d.developed_by_reviewed),
          developed_by_claims: d.developed_by_claims || [],
        };
      });
      saveState();
      render();
      alert("Đã nạp lại tiến độ từ tệp JSON!");
    } catch (err) {
      alert("Lỗi đọc tệp JSON: " + err);
    }
  };
  reader.readAsText(file);
}

document.getElementById("reviewerId").addEventListener("change", saveState);
document.getElementById("filterMode").addEventListener("change", applyFilter);
loadState();
render();
</script>
</body>
</html>
"""


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    gold_items: list[dict[str, Any]] = manifest["gold"]
    if len(gold_items) != 50:
        raise RuntimeError(f"Expected 50 gold items in manifest, got {len(gold_items)}")

    with MANUAL_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        manual_rows = list(csv.DictReader(fh))
    with AUTO_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        auto_rows = list(csv.DictReader(fh))

    gold_ids = {str(item["item_id"]) for item in gold_items}
    manual_by_article: dict[str, list[dict[str, Any]]] = {gid: [] for gid in gold_ids}
    for idx, row in enumerate(manual_rows, start=1):
        aid = (row.get("article_id") or "").strip()
        if aid not in manual_by_article:
            raise RuntimeError(f"Manual relabel article_id not in Gold-50 manifest: {aid}")
        manual_by_article[aid].append({
            "row_id": f"M{idx:03d}",
            "article_id": aid,
            "subject": row.get("subject", ""),
            "relation": row.get("relation", ""),
            "object": row.get("object", ""),
            "evidence_text": row.get("evidence_text", ""),
        })

    auto_by_article: dict[str, list[dict[str, str]]] = {gid: [] for gid in gold_ids}
    for row in auto_rows:
        aid = (row.get("article_id") or "").strip()
        if aid in auto_by_article:
            auto_by_article[aid].append({
                "subject": row.get("subject", ""),
                "relation": row.get("relation", ""),
                "object": row.get("object", ""),
            })

    articles_payload: list[dict[str, Any]] = []
    for item in gold_items:
        aid = str(item["item_id"])
        rel_file = str(item["file"])
        code = Path(rel_file).stem
        body_text = (X1_DIR / rel_file).read_text(encoding="utf-8")
        articles_payload.append({
            "code": code,
            "article_id": aid,
            "source": item.get("source", ""),
            "published_at": item.get("published_at", ""),
            "text_sha256": item.get("text_sha256", ""),
            "body_text": body_text,
            "manual_rows": manual_by_article[aid],
            "auto_rows": auto_by_article[aid],
        })

    payload = {"articles": articles_payload}
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</script>", "<\\/script>")
    html_text = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)

    OUT_HTML_DIR.mkdir(parents=True, exist_ok=True)
    out_html = OUT_HTML_DIR / "phieu_gold50_ontology_v20.html"
    out_html.write_text(html_text, encoding="utf-8")

    print(
        json.dumps(
            {
                "articles_embedded": len(articles_payload),
                "manual_relabel_rows_embedded": sum(len(a["manual_rows"]) for a in articles_payload),
                "auto_rows_embedded": sum(len(a["auto_rows"]) for a in articles_payload),
                "out_html": str(out_html),
                "html_bytes": out_html.stat().st_size,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
