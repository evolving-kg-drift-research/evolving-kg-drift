"""Offline interval explorer made from rechecked calibration cells."""

from __future__ import annotations

import csv
import json
from pathlib import Path

here = Path(__file__).resolve().parent
with (here / "cells_rechecked.csv").open(encoding="utf8") as fp:
    data = list(csv.DictReader(fp))
if len(data) != 120:
    raise ValueError("Expected 120 cells")

html = """<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ROLE48 · Hiệu chuẩn Dev</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f1;color:#152f39;font:16px/1.5 system-ui,sans-serif}
main{max-width:1180px;margin:auto;padding:28px}h1{font-size:clamp(24px,4vw,42px);letter-spacing:-.035em;line-height:1.14;margin:14px 0}
header{font-weight:750;letter-spacing:.12em;font-size:12px;color:#316661}
button{cursor:pointer;border:1px solid #c6d3cf;background:white;font:inherit;color:inherit;padding:6px 13px;border-radius:8px;margin:0 5px 6px 0}
button[aria-pressed=true]{background:#103e49;color:white}section{overflow:auto;background:white;border:1px solid #dce3df;border-radius:12px}
table{border-collapse:collapse;min-width:914px;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
td,th{padding:6px 9px;text-align:left;white-space:nowrap}th{background:#eaf0ee}td:nth-child(3){width:44%}
svg{display:block;width:100%;min-width:300px;height:23px}tr.sep{border-top:2px solid #cfdad8}
.summary{font-size:18px;font-weight:650;margin:12px 0}small{display:block;color:#466169;margin-top:14px}
@media print{main{padding:0}td,th{padding:2px 4px}table{min-width:0;font-size:11px}svg{min-width:180px;height:16px}button[aria-pressed=false]{display:none}}
</style><main>
<header>ROLE48 / GPU FRESH &nbsp; · &nbsp; DEV T01–T02 &nbsp; · &nbsp; 20.12.2026</header>
<h1>Ở nhóm nào tỷ lệ gắn cờ ra ngoài dải 2–9%?</h1>
<p>Chọn phương pháp để xem từng ô tại vị trí đánh giá đã khóa. Mỗi điểm là tỷ lệ cờ trên 48 khối, thanh ngang là khoảng Wilson 95% điều chỉnh theo khối. Vùng xanh nhạt là dải Dev.</p>
<nav id="methods" aria-label="Phương pháp"></nav><div id="summary" class="summary" aria-live="polite"></div>
<section><table><thead><tr><th>Mốc · họ · replica</th><th>Bậc</th><th id="axis"></th><th>Tỷ lệ và CI 95% (%)</th><th>Cờ / tổng</th><th>Kết luận</th></tr></thead><tbody id="rows"></tbody></table></section>
<small>EB là ứng viên B2 theo D6. Các đối chiếu cùng dữ liệu không thay đổi quyết định đã khóa. Mỗi ID có mặt ở nhiều khối. “Chưa rõ” nghĩa là chưa thể chứng nhận đạt. Đối chứng âm không đo độ nhạy phát hiện drift thật.</small></main>
<script>
const data=DATA,labels={EB:"EB · B2 chính",B1:"B1",equal_mass:"Trọng số đều",QR:"QR",EB_group:"EB theo bậc"};
const state={INSIDE:["Đạt","#087665"],CLEAR_FAIL:["Trượt rõ","#b33014"],INCONCLUSIVE:["Chưa rõ","#946100"]};
const el=id=>document.getElementById(id),fmt=x=>(100*x).toFixed(2).replace(".",","),x=v=>10+v*1200;
const axes=[0,5,10,15,20,25,30];
const draw=(body)=>'<svg viewBox="0 0 380 24" preserveAspectRatio="none" aria-hidden="true">'+body+'</svg>';
el("axis").innerHTML=draw(axes.map(t=>'<text font-size="12" x="'+x(t/100)+'" y="17" text-anchor="middle">'+t+'%</text>').join(''));
for(const [k,name] of Object.entries(labels)){
 const b=document.createElement('button');b.textContent=name;b.dataset.k=k;b.onclick=()=>show(k);el("methods").append(b);
}
function show(k){
 document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.k===k));
 const rows=data.filter(v=>v.method===k);
 el("summary").textContent=Object.keys(state).map(s=>state[s][0]+" "+rows.filter(v=>v.status===s).length+"/24").join("   ·   ");
 el("rows").innerHTML=rows.map(r=>{
 const [title,c]=state[r.status];
 const chart=draw('<rect x="34" width="84" height="24" fill="#d8f1e8"/>'+axes.map(t=>'<path d="M'+x(t/100)+' 0v24" stroke="#dce3e5"/>').join("")+
 '<path d="M'+x(+r.lo)+' 12H'+x(+r.hi)+'" stroke="'+c+'" stroke-width="2.5"/><circle cx="'+x(+r.p)+'" cy="12" r="4" fill="'+c+'"/>');
 return '<tr class="'+(r.bucket==="0"?"sep":"")+'"><td>'+r.snapshot+' · '+r.family+' · '+r.replica+'</td><td>'+["0–2","3–5","≥6"][+r.bucket]+'</td><td>'+chart+'</td><td><b>'+fmt(r.p)+'</b> ['+fmt(r.lo)+'–'+fmt(r.hi)+']</td><td>'+r.hits+' / '+r.n+'</td><td style="font-weight:650;color:'+c+'">'+title+'</td></tr>'
 }).join("");
}
show("EB")
</script></html>"""
with (here / "calibration.html").open("x", encoding="utf8") as fp:
    fp.write(html.replace("=DATA,", "=" + json.dumps(data, ensure_ascii=False) + ","))
