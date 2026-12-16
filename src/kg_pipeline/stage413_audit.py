"""Stage 4.13 read-only technical audit suite, S413-POST412-V1 blind pack builder, and scorer."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from temporal.evidence_time import parse_aware
from temporal.schema import ContractError

from .contract_authority import audit_machine_contract
from .hashing import sha256_file, sha256_json, sha256_text
from .stage412_production import S49_HANDOFF, load_mentions_by_claim_id

Row = dict[str, Any]
ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / "outputs"
S412_DIR = OUTPUTS / "m1_s412_production_20261214"
S46_QUEUE = OUTPUTS / "m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
BODY_DIR = OUTPUTS / "m1_s45_expansion_full_20261208/workspace"
TWINS_PATH = BODY_DIR / "twin_pairs_ge_090.jsonl"
GOLD50_PATH = OUTPUTS / "s49_gold_v20_migration/gold50_v20_canonical.json"
WORKS_AT_DEV_PATH = OUTPUTS / "m1_s410_readiness_20261213_v2/works_at_sample.json"
R3_BLIND_PATH = OUTPUTS / "m1_s411_r3_blind_20261214/sample.json"

PACK_ID = "S413-POST412-V1"
DRAW_SALT = "s413-post412-v1"
ORDER_SALT = "s413-post412-order-v1"
ALLOCATION: dict[str, int] = {
    "succeeded_by": 6,
    "based_on": 8,
    "acquired_by": 10,
    "invested_in": 10,
    "version_of": 10,
    "integrated_into": 10,
    "partners_with": 10,
    "released_by": 12,
    "works_at": 12,
    "developed_by": 12,
}
RUBRIC_LABELS: tuple[str, ...] = (
    "SUPPORTED",
    "WRONG_RELATION_OR_DIRECTION",
    "WRONG_STAGE_OR_NON_ACTIVE",
    "UNSUPPORTED_OR_HALLUCINATED",
    "REVIEW",
)
_TOK_RE = re.compile(r"[0-9a-zA-ZÀ-ỹ]+")


def _dump_json(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        fh.write("\n")


def _wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return round(max(0.0, center - half), 6), round(min(1.0, center + half), 6)


def audit_entity_linking(em_rows: list[Row], fv_rows: list[Row]) -> tuple[list[Row], dict[str, Any]]:
    """Audit all entity_map_v2 merges (exhaustive) and quantify top-entity alias fragmentation."""
    by_eid: dict[str, list[Row]] = defaultdict(list)
    for r in em_rows:
        by_eid[str(r["canonical_entity_id"])].append(r)

    fv_mentions: Counter[str] = Counter()
    for r in fv_rows:
        if r.get("relation_id") != "is_CEO_of":
            fv_mentions[str(r["subject_id"])] += 1
            fv_mentions[str(r["object_id"])] += 1

    merges: list[Row] = []
    for eid, group in sorted(by_eid.items()):
        if len(group) > 1:
            mentions = sorted(str(x["mention"]) for x in group)
            merges.append({
                "canonical_entity_id": eid,
                "mention_count": len(mentions),
                "mentions": " | ".join(mentions),
                "fact_version_mentions": fv_mentions[eid],
                "earliest_mapping_available_at": min(str(x["mapping_available_at"]) for x in group),
            })

    # Candidate alias fragmentation on entities with >= 10 non-CEO FactVersion mentions
    top_eids = [eid for eid, cnt in fv_mentions.most_common() if cnt >= 10 and eid in by_eid]
    rep_tokens: dict[str, set[str]] = {}
    rep_label: dict[str, str] = {}
    for eid in top_eids:
        label = min(str(x["mention"]) for x in by_eid[eid])
        rep_label[eid] = label
        rep_tokens[eid] = {t.lower() for t in _TOK_RE.findall(label) if len(t) >= 2}

    frag_candidates: list[Row] = []
    for i, a in enumerate(top_eids):
        ta = rep_tokens[a]
        if not ta:
            continue
        for b in top_eids[i + 1 :]:
            tb = rep_tokens[b]
            if not tb or ta == tb:
                continue
            if ta.issubset(tb) or tb.issubset(ta):
                smaller, larger = (ta, tb) if len(ta) < len(tb) else (tb, ta)
                if len(smaller) >= 1 and len(larger) - len(smaller) <= 2:
                    frag_candidates.append({
                        "entity_a": a,
                        "label_a": rep_label[a],
                        "mentions_a": fv_mentions[a],
                        "entity_b": b,
                        "label_b": rep_label[b],
                        "mentions_b": fv_mentions[b],
                        "match_basis": "token_subset_candidate",
                    })

    frag_report = {
        "entity_map_version": "entity_map_v2",
        "policy": "FROZEN_NO_POSTHOC_MUTATION",
        "entity_mapping_versions_total": len(em_rows),
        "unique_canonical_entities": len(by_eid),
        "merged_clusters_total": len(merges),
        "top_entities_ge_10_mentions": len(top_eids),
        "candidate_fragmentation_pairs_top_entities": len(frag_candidates),
        "top_fragmentation_candidates": frag_candidates[:30],
    }
    return merges, frag_report


def audit_source_copying(lin_rows: list[Row], twin_rows: list[Row]) -> dict[str, Any]:
    """Quantify independent sources vs same-URL VnExpress twins vs same-article multi-quotes."""
    by_bv: dict[str, list[Row]] = defaultdict(list)
    by_lfid: dict[str, list[Row]] = defaultdict(list)
    for r in lin_rows:
        by_bv[str(r["body_variant_id"])].append(r)
        by_lfid[str(r["logical_fact_id"])].append(r)

    corr_lfids = [g for g in by_lfid.values() if len(g) > 1]
    multi_source_id = sum(1 for g in corr_lfids if len({r["source_id"] for r in g}) > 1)
    multi_source_url = sum(1 for g in corr_lfids if len({r["source_url"] for r in g}) > 1)
    single_url_only_corr = len(corr_lfids) - multi_source_url
    same_bv_multi_quote = sum(1 for g in corr_lfids if len({r["body_variant_id"] for r in g}) < len(g))

    active_twins = [
        t for t in twin_rows if t["left_body_variant_id"] in by_bv and t["right_body_variant_id"] in by_bv
    ]
    cross_source_twins = sum(1 for t in active_twins if t.get("cross_source"))
    same_url_twins = 0
    twin_shared_pairs = 0
    twin_corrob_lfids: set[str] = set()
    twin_by_source: Counter[str] = Counter()
    for t in active_twins:
        l_rows = by_bv[t["left_body_variant_id"]]
        r_rows = by_bv[t["right_body_variant_id"]]
        twin_by_source[str(t.get("left_source_id") or "")] += 1
        if {x["source_url"] for x in l_rows} & {x["source_url"] for x in r_rows}:
            same_url_twins += 1
        shared = {x["logical_fact_id"] for x in l_rows} & {x["logical_fact_id"] for x in r_rows}
        if shared:
            twin_shared_pairs += 1
            twin_corrob_lfids |= shared

    return {
        "total_fact_versions": len(lin_rows),
        "total_lfids": len(by_lfid),
        "corroborated_lfids": len(corr_lfids),
        "multi_source_id_lfids": multi_source_id,
        "multi_source_url_lfids": multi_source_url,
        "single_url_only_corroborated_lfids": single_url_only_corr,
        "same_body_variant_multi_quote_lfids": same_bv_multi_quote,
        "twin_pairs_total_s45": len(twin_rows),
        "active_twin_pairs_in_s412": len(active_twins),
        "active_twin_pairs_by_source": dict(twin_by_source),
        "cross_source_twins_in_s412": cross_source_twins,
        "same_url_twins_in_s412": same_url_twins,
        "diff_url_twins_in_s412": len(active_twins) - same_url_twins,
        "twin_pairs_sharing_lfid": twin_shared_pairs,
        "unique_lfids_corroborated_by_twins": len(twin_corrob_lfids),
    }


def _render_review_html(rows: list[Row], texts: dict[str, str], sample_hash: str, *, pack_id: str = PACK_ID) -> str:
    pack = {"hash": sample_hash, "rows": rows, "text": texts}
    pack_json = json.dumps(pack, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kiểm toán Stage 4.13 · {len(rows)} FactVersion</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f6f5;color:#162f39;font:16px/1.55 system-ui}}header{{background:#103745;color:white;padding:15px 4%;display:flex;gap:18px;align-items:center;flex-wrap:wrap}}header strong{{margin-right:auto}}main{{max-width:1320px;margin:20px auto;padding:0 3%}}section,aside{{background:white;border:1px solid #d8e6e4;border-radius:12px;padding:22px}}article{{display:grid;grid-template-columns:1.5fr 1fr;gap:18px}}nav{{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin-bottom:15px}}button,select,textarea,input{{font:inherit;color:inherit;padding:8px 12px;border:1px solid #b4c9ca;border-radius:7px;background:white}}button{{cursor:pointer;color:#143846}}button:hover{{background:#e4f4ef}}.go{{background:#056961;color:white}}.go:hover{{background:#094e49}}h1{{font-size:22px;margin:0 0 10px}}small{{color:#486575;overflow-wrap:anywhere}}#body{{white-space:pre-wrap;overflow:auto;height:57vh;margin-top:14px;padding:8px;line-height:1.8}}mark{{background:#ffeb99}}label{{display:block;margin:14px 0 5px}}textarea,aside select,input{{width:100%}}#msg{{color:#8b3709}}#jump{{max-width:38vw}}progress{{accent-color:#7ee0c5}}@media(max-width:900px){{article{{display:block}}#body{{height:37vh}}}}
</style>
<header><strong>Kiểm toán Stage 4.13 · {pack_id}</strong><span id="count"></span><progress id="bar" max="{len(rows)}"></progress><button id="import">Nhập sổ</button><button id="export">Xuất JSONL</button><input type="file" id="file" hidden></header>
<main><nav><button id="prev">← Trước</button><select id="jump"></select><button id="next">Sau →</button><button id="open">Chưa duyệt</button><button id="focusQuote">Đến trích dẫn</button></nav>
<article><section><h1 id="title"></h1><small id="meta"></small><div id="body"></div></section>
<aside><b>Đánh giá FactVersion hậu Stage 4.12</b><p>Đọc ngữ cảnh bài báo quanh đoạn tô sáng. Kiểm tra đúng bộ ba (chủ thể → quan hệ → đối tượng), đúng chiều, và đúng trạng thái hiệu lực (đã hoàn thành / đang giữ vai trò, không phải tin đồn hay quá khứ).</p>
<label for="who">Mã người duyệt</label><input id="who" maxlength="80">
<label for="act">Kết luận</label><select id="act"><option value="">Chọn kết luận…</option><option value="SUPPORTED">SUPPORTED — Đủ bằng chứng hiệu lực</option><option value="WRONG_RELATION_OR_DIRECTION">WRONG_RELATION_OR_DIRECTION — Sai quan hệ hoặc ngược chiều</option><option value="WRONG_STAGE_OR_NON_ACTIVE">WRONG_STAGE_OR_NON_ACTIVE — Tin đồn / chưa hoàn thành / vai trò quá khứ</option><option value="UNSUPPORTED_OR_HALLUCINATED">UNSUPPORTED_OR_HALLUCINATED — Thiếu bằng chứng / gán nhầm thực thể</option><option value="REVIEW">REVIEW — Mơ hồ, cần phân xử thêm</option></select>
<label for="note">Lý do và bằng chứng</label><textarea id="note" rows="4"></textarea><button class="go" id="save">Ghi và tiếp tục</button><p id="msg" role="status"></p>
<small>Sổ ghi nối tiếp có chuỗi SHA-256. Xuất JSONL trước khi đóng trình duyệt. Không thay đổi dữ liệu Production.</small></aside></article></main>
<script>
const pack={pack_json};
const $=id=>document.getElementById(id),rows=pack.rows,key='{pack_id.lower()}-'+pack.hash.slice(0,12),actions={json.dumps(list(RUBRIC_LABELS))};
let i=0,log=[],last=new Map(),busy=false;
const hash=async text=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),x=>x.toString(16).padStart(2,'0')).join('');
function show(n){{i=(n+rows.length)%rows.length;const r=rows[i],s=Array.from(pack.text[r.body_variant_id]),p=last.get(r.fact_version_id);
$('jump').value=i;$('title').textContent=r.subject+' → '+r.relation+' → '+r.object;
const extra=[r.event_stage?'stage='+r.event_stage:'',r.org_role?'role='+r.org_role:''].filter(Boolean).join(' · ');
$('meta').textContent=r.source_id+' · '+r.fact_version_id+(extra?' · '+extra:'')+' · ['+r.start+', '+r.end+')';
const m=document.createElement('mark');m.textContent=s.slice(r.start,r.end).join('');$('body').replaceChildren(s.slice(0,r.start).join(''),m,s.slice(r.end).join(''));
$('act').value=p?.action||'';$('note').value=p?.reason||'';$('count').textContent=last.size+' / '+rows.length+' đã ghi';$('bar').value=last.size;$('focusQuote').click()}}
$('focusQuote').onclick=()=>{{const d=$('body');d.scrollTop+=d.querySelector('mark').getBoundingClientRect().top-d.getBoundingClientRect().top-d.clientHeight*.25}};
rows.forEach((r,n)=>$('jump').add(new Option(String(n+1).padStart(3,'0')+' · ['+r.relation+'] '+r.subject+' → '+r.object,n)));
$('prev').onclick=()=>show(i-1);$('next').onclick=()=>show(i+1);$('jump').onchange=e=>show(+e.target.value);
$('open').onclick=()=>{{for(let k=1;k<=rows.length;k++){{let n=(k+i)%rows.length;if(!last.has(rows[n].fact_version_id))return show(n)}}$('msg').textContent='Đã ghi đủ. Hãy xuất sổ.'}};
function persist(){{try{{localStorage.setItem(key,JSON.stringify(log))}}catch{{$('msg').textContent='Không lưu được trong trình duyệt. Hãy xuất sổ ngay.'}}}}
$('save').onclick=async()=>{{if(busy)return;let r=rows[i],reviewer=$('who').value.trim(),action=$('act').value,reason=$('note').value.trim();
if(!reviewer||!action||!reason){{$('msg').textContent='Cần mã người duyệt, kết luận và lý do.';return}}
busy=true;try{{const p={{sample:pack.hash,sequence:log.length+1,previous:log.at(-1)?.sha256||null,fact_version_id:r.fact_version_id,claim_id:r.claim_id,quote_sha256:r.quote_sha256,reviewer,action,reason,time:new Date().toISOString()}};
const payload=JSON.stringify(p);log.push({{payload,sha256:await hash(payload)}});last.set(r.fact_version_id,p);$('msg').textContent='Đã ghi vào sổ.';persist();show(i+1)}}finally{{busy=false}}}};
$('export').onclick=()=>{{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([log.map(x=>JSON.stringify(x)).join('\\n')+'\\n'],{{type:'application/x-ndjson'}}));a.download='{pack_id.lower().removesuffix("-v1")}-{len(rows)}-'+Date.now()+'.jsonl';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}};
async function restore(data){{if(busy)return;busy=true;try{{let map=new Map(),prev=null,n=0;for(const x of data){{let p=JSON.parse(x.payload),r=rows.find(a=>a.fact_version_id===p.fact_version_id);
if(!r||p.sample!==pack.hash||p.quote_sha256!==r.quote_sha256||p.sequence!==++n||p.previous!==prev||await hash(x.payload)!==x.sha256||!actions.includes(p.action)||!p.reason.trim()||!p.reviewer.trim())throw Error();prev=x.sha256;map.set(p.fact_version_id,p)}}
if(log.some((x,n)=>data[n]?.sha256!==x.sha256))throw Error();log=data;last=map;persist();show(i);$('msg').textContent='Đã kiểm tra sổ.'}}catch{{$('msg').textContent='Sổ sai chuỗi hoặc xung đột với bản hiện tại.'}}finally{{busy=false}}}};
$('import').onclick=()=>$('file').click();$('file').onchange=async e=>{{try{{await restore((await e.target.files[0].text()).trim().split(/\\r?\\n/).map(x=>JSON.parse(x)))}}catch{{$('msg').textContent='Không đọc được sổ.'}}}};
show(0);try{{const saved=localStorage.getItem(key);if(saved)restore(JSON.parse(saved))}}catch{{$('msg').textContent='Hãy xuất bản sao trước khi đóng.'}}
</script></html>
"""


def draw_s413_blind_sample(
    *,
    fv_rows: list[Row],
    lin_rows: list[Row],
    mentions_by_cid: dict[str, tuple[str, str]],
    body_by_aid: dict[str, str],
    excluded_shas: set[str],
    excluded_bvs: set[str],
    allocation: dict[str, int] | None = None,
) -> tuple[list[Row], dict[str, str], dict[str, Any]]:
    """Deterministically draw 100 fresh effective FactVersions (1 per distinct source_url)."""
    alloc = allocation or ALLOCATION
    lin_by_fvid = {str(r["fact_version_id"]): r for r in lin_rows}
    stratum_totals: Counter[str] = Counter()
    by_rel_fresh: dict[str, list[tuple[Row, Row]]] = defaultdict(list)

    for fv in fv_rows:
        fvid = str(fv["fact_version_id"])
        lin = lin_by_fvid[fvid]
        if not lin.get("is_effective_3b1_projectable"):
            continue
        rel = str(fv["relation_id"])
        stratum_totals[rel] += 1
        if str(lin["body_sha256"]) in excluded_shas or str(lin["body_variant_id"]) in excluded_bvs:
            continue
        by_rel_fresh[rel].append((fv, lin))

    used_urls: set[str] = set()
    used_bvs: set[str] = set()
    selected: list[Row] = []

    for rel, target_n in alloc.items():
        pool = by_rel_fresh.get(rel, [])
        pool_sorted = sorted(
            pool,
            key=lambda pair: hashlib.sha256(f"{DRAW_SALT}|{pair[0]['fact_version_id']}".encode("utf-8")).hexdigest(),
        )
        picked = 0
        for fv, lin in pool_sorted:
            if picked >= target_n:
                break
            url = str(lin["source_url"])
            bv = str(lin["body_variant_id"])
            if url in used_urls or bv in used_bvs:
                continue
            body = body_by_aid[bv]
            start = int(fv["evidence_span_start"])
            end = int(fv["evidence_span_end"])
            quote = body[start:end]
            if sha256_text(quote) != str(fv["evidence_text_hash"]):
                raise ContractError(f"Span hash mismatch on {fv['fact_version_id']}")
            subj, obj = mentions_by_cid[str(lin["claim_id"])]
            selected.append({
                "fact_version_id": str(fv["fact_version_id"]),
                "claim_id": str(lin["claim_id"]),
                "body_variant_id": bv,
                "source_id": str(fv["source_id"]),
                "source_url": url,
                "subject": subj,
                "relation": rel,
                "object": obj,
                "event_stage": fv.get("event_stage"),
                "org_role": fv.get("org_role"),
                "start": start,
                "end": end,
                "quote_sha256": str(fv["evidence_text_hash"]),
                "evidence_quote": quote,
            })
            used_urls.add(url)
            used_bvs.add(bv)
            picked += 1
        if picked != target_n:
            raise ContractError(f"Insufficient fresh distinct URLs for {rel}: got {picked} < {target_n}")

    selected.sort(
        key=lambda r: hashlib.sha256(f"{ORDER_SALT}|{r['fact_version_id']}".encode("utf-8")).hexdigest()
    )
    texts = {r["body_variant_id"]: body_by_aid[r["body_variant_id"]] for r in selected}
    sample_hash = sha256_json(selected)
    receipt = {
        "pack_id": PACK_ID,
        "draw_salt": DRAW_SALT,
        "order_salt": ORDER_SALT,
        "n_total": len(selected),
        "distinct_urls": len({r["source_url"] for r in selected}),
        "distinct_articles": len({r["body_variant_id"] for r in selected}),
        "zero_overlap_verified": True,
        "allocation": dict(alloc),
        "stratum_effective_population": dict(sorted(stratum_totals.items())),
        "sample_sha256": sample_hash,
    }
    return selected, texts, receipt


def score_s413_ledger(
    *,
    sample_rows: list[Row],
    stratum_totals: dict[str, int],
    ledger_lines: list[dict[str, Any]],
    sample_hash: str,
    lock_timestamp_iso: str,
) -> dict[str, Any]:
    """Verify SHA-256 chained human ledger and compute Horvitz-Thompson precision & verdict."""
    lock_dt = parse_aware(lock_timestamp_iso)
    if lock_dt is None:
        raise ContractError(f"Invalid lock_timestamp_iso: {lock_timestamp_iso!r}")
    row_by_fvid = {str(r["fact_version_id"]): r for r in sample_rows}

    prev_sha: str | None = None
    latest_by_fvid: dict[str, Row] = {}
    for idx, entry in enumerate(ledger_lines, start=1):
        payload_str = entry.get("payload")
        digest = entry.get("sha256")
        if not isinstance(payload_str, str) or sha256_text(payload_str) != digest:
            return {"status": "BLOCKED", "reason": f"HASH_MISMATCH_AT_LINE_{idx}"}
        p = json.loads(payload_str)
        fvid = str(p.get("fact_version_id") or "")
        row = row_by_fvid.get(fvid)
        if (
            row is None
            or p.get("sample") != sample_hash
            or p.get("quote_sha256") != row["quote_sha256"]
            or p.get("sequence") != idx
            or p.get("previous") != prev_sha
            or p.get("action") not in RUBRIC_LABELS
            or not str(p.get("reason") or "").strip()
            or not str(p.get("reviewer") or "").strip()
        ):
            return {"status": "BLOCKED", "reason": f"INVALID_LEDGER_RECORD_AT_LINE_{idx}"}
        t_dt = parse_aware(str(p.get("time") or ""))
        if t_dt is None or t_dt < lock_dt:
            return {"status": "BLOCKED", "reason": f"TIMESTAMP_PRECEDES_LOCK_AT_LINE_{idx}"}
        prev_sha = digest
        latest_by_fvid[fvid] = p

    if len(latest_by_fvid) != len(sample_rows):
        return {"status": "BLOCKED", "reason": f"INCOMPLETE_COVERAGE:{len(latest_by_fvid)}/{len(sample_rows)}"}

    open_reviews = [fvid for fvid, p in latest_by_fvid.items() if p["action"] == "REVIEW"]
    if open_reviews:
        return {"status": "BLOCKED", "reason": f"OPEN_REVIEW_ITEMS:{len(open_reviews)}", "open_review_ids": sorted(open_reviews)}

    label_counts = Counter(p["action"] for p in latest_by_fvid.values())
    total_n = len(sample_rows)
    total_supp = label_counts["SUPPORTED"]
    unweighted_p = total_supp / total_n
    unweighted_ci = _wilson_ci(total_supp, total_n)

    pop_total = sum(stratum_totals.values())
    per_rel: dict[str, dict[str, Any]] = {}
    p_ht = 0.0
    var_ht = 0.0
    major_breaches: list[str] = []

    by_rel_rows: dict[str, list[Row]] = defaultdict(list)
    for r in sample_rows:
        by_rel_rows[str(r["relation"])].append(r)

    for rel, rel_rows in sorted(by_rel_rows.items()):
        n_r = len(rel_rows)
        k_r = sum(1 for r in rel_rows if latest_by_fvid[str(r["fact_version_id"])]["action"] == "SUPPORTED")
        p_r = k_r / n_r
        N_r = stratum_totals[rel]
        w_r = N_r / pop_total
        p_ht += w_r * p_r
        if n_r > 1 and N_r > 1:
            fpc = (N_r - n_r) / (N_r - 1)
            var_ht += (w_r * w_r) * fpc * (p_r * (1.0 - p_r) / (n_r - 1))
        per_rel[rel] = {
            "n": n_r,
            "supported": k_r,
            "precision": round(p_r, 6),
            "wilson_95ci": list(_wilson_ci(k_r, n_r)),
            "population_N": N_r,
            "weight": round(w_r, 6),
        }
        if n_r >= 10 and p_r < 0.60:
            major_breaches.append(f"{rel}:{k_r}/{n_r}={p_r:.3f}")

    se_ht = math.sqrt(max(0.0, var_ht))
    ht_ci = [round(max(0.0, p_ht - 1.959963984540054 * se_ht), 6), round(min(1.0, p_ht + 1.959963984540054 * se_ht), 6)]

    if p_ht < 0.70:
        verdict = "FAIL"
    elif p_ht < 0.80 or unweighted_p < 0.75 or major_breaches:
        verdict = "CONDITIONAL_ESCALATE"
    else:
        verdict = "PASS"

    return {
        "status": verdict,
        "n_scored": total_n,
        "label_counts": dict(label_counts),
        "unweighted_precision": round(unweighted_p, 6),
        "unweighted_wilson_95ci": list(unweighted_ci),
        "horvitz_thompson_precision": round(p_ht, 6),
        "horvitz_thompson_95ci": ht_ci,
        "major_relation_breaches": major_breaches,
        "per_relation": per_rel,
    }


def run_build(readiness_dir: Path, blind_dir: Path) -> dict[str, Any]:
    """Generate Stage 4.13 read-only technical audit artifacts and S413-POST412-V1 blind pack."""
    if readiness_dir.exists() or blind_dir.exists():
        raise FileExistsError(f"Output directory already exists: {readiness_dir} or {blind_dir}")

    fv_rows = pq.read_table(S412_DIR / "fact_versions.parquet").to_pylist()
    lin_rows = pq.read_table(S412_DIR / "fact_version_lineage.parquet").to_pylist()
    em_rows = pq.read_table(S412_DIR / "entity_mapping_versions.parquet").to_pylist()
    twin_rows = [json.loads(line) for line in TWINS_PATH.read_bytes().splitlines() if line.strip()]

    merges, frag_report = audit_entity_linking(em_rows, fv_rows)
    copy_report = audit_source_copying(lin_rows, twin_rows)
    schema_audit = audit_machine_contract(ROOT)
    if schema_audit.get("status") != "PASS":
        raise ContractError(f"Schema authority audit failed: {schema_audit}")

    s49_records = [json.loads(line) for line in S49_HANDOFF.read_bytes().splitlines() if line.strip()]
    mentions_by_cid = load_mentions_by_claim_id(s49_records)
    s46_rows = [json.loads(line) for line in S46_QUEUE.read_bytes().splitlines() if line.strip()]
    body_by_aid = {str(q["body_variant_id"]): (BODY_DIR / str(q["body_file"])).read_text(encoding="utf-8") for q in s46_rows}

    gold_shas = {str(a["text_sha256"]) for a in json.loads(GOLD50_PATH.read_bytes())["articles"]}
    works_at_bvs = {str(r["body_variant_id"]) for r in json.loads(WORKS_AT_DEV_PATH.read_bytes())}
    r3_bvs = {str(r["body_variant_id"]) for r in json.loads(R3_BLIND_PATH.read_bytes())}

    sample_rows, texts, receipt = draw_s413_blind_sample(
        fv_rows=fv_rows,
        lin_rows=lin_rows,
        mentions_by_cid=mentions_by_cid,
        body_by_aid=body_by_aid,
        excluded_shas=gold_shas,
        excluded_bvs=works_at_bvs | r3_bvs,
    )
    html_text = _render_review_html(sample_rows, texts, receipt["sample_sha256"])

    readiness_dir.mkdir(parents=True, exist_ok=False)
    blind_dir.mkdir(parents=True, exist_ok=False)

    csv_path = readiness_dir / "entity_linking_44_merges_audit.csv"
    with csv_path.open("x", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["canonical_entity_id", "mention_count", "mentions", "fact_version_mentions", "earliest_mapping_available_at"]
        )
        writer.writeheader()
        writer.writerows(merges)

    _dump_json(readiness_dir / "entity_linking_fragmentation_audit.json", frag_report)
    _dump_json(readiness_dir / "source_copying_audit.json", copy_report)
    _dump_json(
        readiness_dir / "pre_sample_evidence_summary.json",
        {
            "stage": "4.13",
            "status": "IN_PROGRESS_AWAITING_BLIND_REVIEW",
            "schema_audit_status": schema_audit["status"],
            "schema_tables_checked": len(schema_audit.get("tables", [])),
            "entity_linking": {
                "merged_clusters_total": len(merges),
                "candidate_fragmentation_pairs_top_entities": frag_report["candidate_fragmentation_pairs_top_entities"],
            },
            "source_copying": copy_report,
            "blind_pack": receipt,
        },
    )
    _dump_json(
        readiness_dir / "manifest.json",
        {
            "stage": "4.13",
            "pack_id": PACK_ID,
            "hashes": {p.name: sha256_file(p) for p in readiness_dir.iterdir() if p.is_file()},
        },
    )

    _dump_json(blind_dir / "sample.json", sample_rows)
    (blind_dir / "review.html").write_text(html_text, encoding="utf-8", newline="\n")
    receipt["html_sha256"] = sha256_file(blind_dir / "review.html")
    _dump_json(blind_dir / "receipt.json", receipt)
    return {
        "status": "READY_FOR_BLIND_REVIEW",
        "merges_audited": len(merges),
        "fragmentation_candidates": frag_report["candidate_fragmentation_pairs_top_entities"],
        "source_copying": copy_report,
        "blind_pack": receipt,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readiness-dir", required=True, type=Path)
    parser.add_argument("--blind-dir", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run_build(args.readiness_dir, args.blind_dir), sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()
