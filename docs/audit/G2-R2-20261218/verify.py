"""Offline packet verification, independent of ML and scoring dependencies."""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from html import unescape
from pathlib import Path
from zipfile import ZipFile

from build import BLANK, ROOT, build, check


def rows(raw: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def verify(directory: Path) -> None:
    for name, content in build().items():
        check((directory / name).read_bytes() == content, f"Rebuild mismatch: {name}")
    source = ROOT / json.loads((directory / "manifest.json").read_bytes())["source"]
    locked = {
        item["pack_item_id"]: item["body_text"]
        for path in source.glob("blind_*.jsonl")
        for item in map(json.loads, path.read_bytes().splitlines())
        if item["dual_adjudication"]
    }
    mapping = rows((directory / "AB_PRIVATE.csv").read_bytes())
    check({r["pack_item_id"] for r in mapping} == set(locked), "AB source IDs")
    register = rows((directory / "REGISTER_54.csv").read_bytes())
    check(len(register) == len({r["r2_id"] for r in register}) == 54, "Register")
    with ZipFile(directory / "01_R2_AB_28.zip") as first, ZipFile(directory / "02_R2_CDEF_26.zip") as second:
        bodies = dict(re.findall('<section id="(.*?)"><h2>[^<]+</h2><div class="text">(.*?)</div>',
                                 first.read("01_AB.html").decode(), re.S))
        check(len(bodies) == 28 and all(unescape(bodies[r["alias"]]) == locked[r["pack_item_id"]]
                                       for r in mapping), "Article fidelity")
        check(not rows(first.read("01_AB_gold_triples.csv")), "Nonblank gold")
        for packet in (first, second):
            check(packet.testzip() is None, "CRC")
            for name in packet.namelist():
                raw = packet.read(name)
                text = raw.decode("utf-8-sig")
                check(not re.search("owner_|system_|POOL_[AB]|prediction|cross_source|<script|<img|"
                                    "<iframe|Dự đoán liên báo|score_report", text, re.I), name)
                if name.endswith(".html"):
                    for ref in re.findall('href="([^"]+)"', text):
                        check(f'id="{ref[1:]}"' in text if ref.startswith("#") else ref in packet.namelist(), ref)
                if not name.endswith(".csv") or "gold" in name:
                    continue
                data = rows(raw)
                if packet is first:
                    check([r["pack_item_id"] for r in data] == list(bodies), name)
                else:
                    original = [r for r in rows((BLANK.with_name("g2_std_v1_owner_v1") / name).read_bytes())
                                if r["dual_adjudication"] == "True"]
                    check(len(data) == len(original) and all(
                        all(r[k] == v for k, v in old.items() if k in r)
                        for r, old in zip(data, original)
                    ), name)
                    page = packet.read(name[:-3] + "html").decode()
                    check([r["item_id"] for r in data] == re.findall('<section id="([^"]+)">', page), name)
                for row in data:
                    check(all(not v for k, v in row.items() if "(" in k or k == "ghi_chu"), name)
    print("PASS: rebuild, CRC, links, 28 texts, 26 review items, blank labels, disclosure checks")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
