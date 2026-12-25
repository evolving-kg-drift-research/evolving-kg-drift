"""Rebuild the two offline G2 packets from the locked sample and blank workbook only."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
from html import escape
from pathlib import Path
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BLANK = ROOT / "outputs/g2_annotation/g2_std_v1_owner_v2"
PIN = "13efeca53da566b9a90dc44c8163585a905a1f361f297c635c539da56ec25c5f"
STYLE = """<!doctype html><html lang="vi"><meta charset="utf-8"><title>G2 · R2</title>
<style>body{max-width:860px;margin:auto;padding:2rem;font:18px/1.65 system-ui;
color:#183043;overflow-wrap:anywhere}h1,h2,h3,a{color:#00605e}section{border-top:2px solid #aec;
margin-top:2em}td,th{padding:.45em;border:1px solid #bbc}table{border-collapse:collapse}
nav a{display:inline-block;padding:.25em .5em}mark{background:#ffed97}
.text{white-space:pre-wrap}code{background:#edf4f5} @media print{section{break-before:page}}
</style><body id="top">"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(ok: bool, detail: str) -> None:
    if not ok:
        raise ValueError(detail)


def checked(file: Path, digest: str) -> bytes:
    raw = file.read_bytes()
    check(sha(raw) == digest, str(file))
    return raw


def table(columns: list[str], rows: list[dict]) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def page(title: str, parts: dict[str, str]) -> bytes:
    links = "".join(f'<a href="#{key}">{key}</a>' for key in parts)
    body = "".join(f'{part}<a href="#top">↑ Danh sách</a>' for part in parts.values())
    return (STYLE + f"<h1>{title}</h1><nav>{links}</nav>" + body + "</body></html>").encode()


def archive(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for name, data in sorted(files.items()):
            z.writestr(ZipInfo(name), data)
    return buf.getvalue()


def build() -> dict[str, bytes]:
    book = json.loads(checked(BLANK / "workbook_manifest.json", PIN))
    source = ROOT / book["source_pack"]
    pack = json.loads(checked(source / "pack_manifest.json", book["source_pack_manifest_sha256"]))
    blank = {k: checked(BLANK / k, v) for k, v in book["files"].items()}
    locked = {k: checked(source / k, v) for k, v in pack["files"].items()}
    canonical = json.dumps(json.loads(locked["sampling_lock.json"]), sort_keys=True, separators=(",", ":"))
    check(sha(canonical.encode()) == pack["sampling_lock_sha256"], "sampling lock")
    groups: dict[str, list[dict]] = {k: [] for k in "ABCDEF"}
    for name, data in locked.items():
        if name.endswith(".jsonl"):
            for line in data.splitlines():
                item = json.loads(line)
                if item["dual_adjudication"] is True:
                    groups[item["pool"][0]].append(item)
    check([len(g) for g in groups.values()] == [24, 4, 6, 8, 8, 4], "locked counts")

    def guide(number: int) -> bytes:
        return (STYLE + (HERE / f"guide{number}.html").read_text(encoding="utf8")
                + "</body></html>").encode()

    first = {"00_DOC_TRUOC.html": guide(1), "relations.txt": blank["relations.txt"]}
    second = {"00_DOC_TRUOC.html": guide(2)}
    gold = "01_AB_gold_triples.csv"
    first[gold] = blank[gold]
    articles = groups["A"] + groups["B"]
    check(len({r["body_variant_id"] for r in articles}) == 28, "duplicate article")
    articles.sort(key=lambda r: sha(r["pack_item_id"].encode()))
    mapping = []
    sections = {}
    for i, article in enumerate(articles, 1):
        alias = f"R2_{i:03}"
        body = article["body_text"]
        check(bool(body) and sha(body.encode()) == article["body_text_sha256"], alias)
        mapping.append({"alias": alias, **{k: article[k] for k in
                        ("pack_item_id", "pool", "body_variant_id", "body_text_sha256")}})
        sections[alias] = (f'<section id="{alias}"><h2>{alias}</h2>'
                           f'<div class="text">{escape(body)}</div></section>')
    first["01_AB.html"] = page("G2 · 28 bài toàn văn", sections)
    status = "01_AB_trang_thai_bai.csv"
    reader = csv.DictReader(io.StringIO(blank[status].decode("utf-8-sig")))
    ids = [r["pack_item_id"] for r in reader if r["dual_adjudication"] == "True"]
    check(sorted(ids) == sorted(r["pack_item_id"] for r in mapping), status)
    first[status] = table([k for k in reader.fieldnames or [] if k not in ("pool", "dual_adjudication")],
                          [{"pack_item_id": key} for key in sections])
    private = {"AB_PRIVATE.csv": table(list(mapping[0]), mapping)}
    register = [{"pool": r["pool"], "source_id": r["pack_item_id"], "r2_id": r["alias"]}
                for r in mapping]
    counts = {}
    for number, pool, field in [(2, "C", "fact_version_id"), (3, "D", "fact_version_id"),
                                (4, "E", "claim_id"), (5, "F", "logical_fact_id")]:
        name, = [k for k in blank if k.startswith(f"0{number}_") and k.endswith(".csv")]
        reader = csv.DictReader(io.StringIO(blank[name].decode("utf-8-sig")))
        rows = [r for r in reader if r["dual_adjudication"] == "True"]
        expected = {r[field]: r for r in groups[pool]}
        check(len(rows) == len(expected) == len(groups[pool]) and
              {r[field] for r in rows} == set(expected), name)
        html_name = name.replace(".csv", ".html")
        raw = blank["html/" + html_name].decode("utf-8-sig")
        sections = {}
        for row in rows:
            key = row["item_id"]
            item = expected[row[field]]
            for col in item.keys() & row.keys() - {"dual_adjudication", "pool", "sources"}:
                check(row[col] == item[col], key + col)
            match, = re.findall(f'<section id="{re.escape(key)}">.*?</section>', raw, re.S)
            if pool == "F":
                match, n = re.subn('<div class="meta">Dự đoán liên báo.*?</div>', "", match)
                check(n == 1 and match.count("<tr>") == len(item["fact_version_ids"]), key)
            sections[key] = match
        check(len(sections) == len(rows), name)
        counts[pool] = list(sections)
        register.extend({"pool": pool, "source_id": row[field], "r2_id": row["item_id"]}
                        for row in rows)
        second[html_name] = page(f"G2 · {pool} · {len(rows)} mục", sections)
        columns = list(rows[0])
        if pool == "F":
            reveal = ["item_id", "system_cross_source_prediction", "system_cross_source_twins",
                      "system_within_source_twins", "copy_classification_correct(1/0)", "ghi_chu"]
            private["03_F_AFTER_LOCK.csv"] = table(reveal, rows)
            columns = [k for k in columns if not k.startswith(("system_", "copy_classification"))]
        second[name] = table(columns, rows)
    private["REGISTER_54.csv"] = table(
        ["pool", "source_id", "r2_id", "r1_ref", "r2_ref", "status", "case_ids", "reviewer", "reviewed_at"],
        register,
    )
    private["ADJUDICATION.csv"] = table(
        ["case_id", "r2_id", "field_or_triple", "r1_raw", "r2_raw", "r1_ref", "r2_ref",
         "evidence_ref", "rule_ref", "reason", "final_value", "status", "adjudicator",
         "decided_at", "supersedes"], [],
    )
    payload = {"01_R2_AB_28.zip": archive(first), "02_R2_CDEF_26.zip": archive(second), **private}
    manifest = {"version": "G2-R2-20261218", "template_sha256": PIN, "source": book["source_pack"],
                "pack_sha256": book["source_pack_manifest_sha256"], "lock_canonical_sha256": pack["sampling_lock_sha256"],
                "lock_file_sha256": pack["files"]["sampling_lock.json"],
                "builder_sha256": sha(Path(__file__).read_bytes()), "items": counts,
                "files": {k: sha(v) for k, v in payload.items()},
                "members": {k: sha(v) for k, v in {**first, **second}.items() if k != "00_DOC_TRUOC.html"},
                "guides": [sha(guide(n)) for n in (1, 2)]}
    payload["manifest.json"] = json.dumps(manifest, indent=2).encode()
    return payload


if __name__ == "__main__":
    destination = Path(sys.argv[1])
    files = build()
    destination.mkdir(exist_ok=False)
    for filename, content in files.items():
        with (destination / filename).open("xb") as out:
            out.write(content)
