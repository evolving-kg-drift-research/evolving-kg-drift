"""Append 3 E3 + post-hoc diagnostics slides to reports/defense/Scope_C.pptx using stdlib OOXML."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
PPTX = ROOT / "reports/defense/Scope_C.pptx"
FIG_DIR = ROOT / "reports/figures_c/p6"
E3_SUMMARY = ROOT / "outputs/ext_20261221_v1/analysis_e3/summary.json"

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_SLIDE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"
REL_LAYOUT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout"
REL_IMAGE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
CT_SLIDE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"


def textbox(sp_id: int, name: str, x: int, y: int, cx: int, cy: int, text: str, size: int = 1600, bold: bool = False, color: str = "173249") -> str:
    paras = []
    for line in text.split("\n"):
        b = ' b="1"' if bold else ""
        paras.append(
            f'<a:p><a:r><a:rPr lang="vi-VN" sz="{size}"{b}><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="Arial"/></a:rPr><a:t>{escape(line)}</a:t></a:r></a:p>'
        )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="{escape(name)}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{"".join(paras)}</p:txBody></p:sp>'
    )


def picture(sp_id: int, name: str, rid: str, x: int, y: int, cx: int, cy: int) -> str:
    return (
        f'<p:pic><p:nvPicPr><p:cNvPr id="{sp_id}" name="{escape(name)}"/><p:cNvPicPr/><p:nvPr/></p:nvPicPr>'
        f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
    )


def table_xml(sp_id: int, x: int, y: int, cx: int, cy: int, col_widths: list[int], rows: list[list[str]]) -> str:
    grid = "".join(f'<a:gridCol w="{w}"/>' for w in col_widths)
    trs = []
    rh = cy // len(rows)
    for r_idx, row in enumerate(rows):
        fill = "006F69" if r_idx == 0 else ("E8F4F2" if r_idx % 2 == 0 else "FFFFFF")
        tcolor = "FFFFFF" if r_idx == 0 else "173249"
        b = ' b="1"' if r_idx == 0 else ""
        tcs = []
        for cell in row:
            tcs.append(
                f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>'
                f'<a:p><a:r><a:rPr lang="vi-VN" sz="1300"{b}><a:solidFill><a:srgbClr val="{tcolor}"/></a:solidFill>'
                f'<a:latin typeface="Arial"/></a:rPr><a:t>{escape(cell)}</a:t></a:r></a:p></a:txBody>'
                f'<a:tcPr marL="90000" marR="90000" marT="45000" marB="45000" anchor="ctr">'
                f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr></a:tc>'
            )
        trs.append(f'<a:tr h="{rh}">{"".join(tcs)}</a:tr>')
    return (
        f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{sp_id}" name="Table{sp_id}"/>'
        f'<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></p:xfrm>'
        f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid}</a:tblGrid>{"".join(trs)}</a:tbl>'
        f'</a:graphicData></a:graphic></p:graphicFrame>'
    )


def wrap_slide(shapes: str) -> bytes:
    xml = (
        f'<?xml version="1.0" encoding="utf-8"?>'
        f'<p:sld xmlns:a="{NS_A}" xmlns:r="{NS_R}" xmlns:p="{NS_P}">'
        f'<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        f'<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        f'<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        f'{shapes}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
    )
    return xml.encode("utf8")


def slide_rels(extra_images: list[tuple[str, str]]) -> bytes:
    items = [f'<Relationship Type="{REL_LAYOUT}" Target="/ppt/slideLayouts/slideLayout7.xml" Id="rId1"/>']
    for rid, target in extra_images:
        items.append(f'<Relationship Type="{REL_IMAGE}" Target="{target}" Id="{rid}"/>')
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{"".join(items)}</Relationships>'
    ).encode("utf8")


def main() -> None:
    summary = json.loads(E3_SUMMARY.read_text(encoding="utf8"))
    counts = summary["counts"]
    noise = summary["noise"]

    with zipfile.ZipFile(PPTX, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}

    # Avoid duplicating if run more than once
    if "ppt/slides/slide12.xml" in entries:
        print("Slides 12-14 already present; skipping duplicate append.")
        return

    # 3 PNG images to embed
    media = {
        "ppt/media/p6_e3_noise.png": (FIG_DIR / "e3_noise_4graphs.png").read_bytes(),
        "ppt/media/p6_e3_calib.png": (FIG_DIR / "e3_calibration_comparison.png").read_bytes(),
        "ppt/media/p6_e3_mech.png": (FIG_DIR / "e3_mechanism_decomp.png").read_bytes(),
    }
    entries.update(media)

    def ds_counts(ds: str) -> tuple[int, int, int]:
        vals = [v["state"] for k, v in summary["main"].items() if k.startswith(ds + "/")]
        return vals.count("PASS"), vals.count("CLEAR_FAIL"), vals.count("INCONCLUSIVE")

    w_p, w_f, w_i = ds_counts("WN18RR")
    f_p, f_f, f_i = ds_counts("FACT")
    r_p, r_f, r_i = ds_counts("RELATION")

    # Slide 12: E3 4-graph results table
    rows = [
        ["Đồ thị", "Quy mô (Nút / QH / Cạnh)", "RQ1 giảm", "Thấp − Hub", "E3 (PASS/FAIL/INC)"],
        ["Dev nội bộ (T01/02/05)", "296–1.422 nút · 9–10 QH", "48/48", "+0,1394 → +0,2218", "B1: 14 / 7 / 15 (36 ô)"],
        ["FACT S1", "10.512 / 237 / 37.214", f"{noise['FACT']['ordered']}/16", f"+{noise['FACT']['difference']:.5f}".replace(".", ","), f"{f_p} / {f_f} / {f_i}"],
        ["RELATION S1", "11.557 / 49 / 59.291", f"{noise['RELATION']['ordered']}/16", f"+{noise['RELATION']['difference']:.5f}".replace(".", ","), f"{r_p} / {r_f} / {r_i}"],
        ["WN18RR (gộp)", "40.559 / 11 / 86.835", f"{noise['WN18RR']['ordered']}/16", f"{noise['WN18RR']['difference']:.5f}".replace(".", ","), f"{w_p} / {w_f} / {w_i}"],
    ]
    s12 = (
        textbox(2, "Kicker", 550000, 320000, 11000000, 350000, "E3 · ĐỐI CHỨNG NGOÀI (TỔNG HỢP P6)", 1300, True, "006F69")
        + textbox(3, "Title", 550000, 680000, 11000000, 650000, "Bảng kết quả bốn đồ thị · 864/864 mô hình, 48 checkpoint", 2600, True, "173249")
        + table_xml(4, 550000, 1550000, 11092000, 3100000, [2500000, 2700000, 1250000, 2142000, 2500000], rows)
        + textbox(
            5,
            "Takeaway",
            550000,
            5000000,
            11092000,
            1350000,
            f"• Tổng 57 ô chính E3: {counts['PASS']} PASS / {counts['CLEAR_FAIL']} CLEAR_FAIL / {counts['INCONCLUSIVE']} INCONCLUSIVE (242/242 SHA-256 đã xác minh).\n"
            "• FACT S1 đạt 19/19 ô chính nhưng tỷ lệ báo xa khác quan hệ là 11,33% (random) và 11,87% (degree), chưa có CI hợp lệ.\n"
            "• RELATION S1 trượt cả 4 ô hiệu chuẩn tăng trưởng (10,79%–22,83%); hai ô độ nhạy hub đạt 64/64 nhưng thiếu CI.\n"
            "• Không quy kết khác biệt cho riêng số quan hệ. Giữ D6–D10; G2 chờ chấm kép; G3 chưa chứng nhận.",
            1500,
            False,
            "435E70",
        )
    )

    # Slide 13: Noise & calibration charts
    s13 = (
        textbox(2, "Kicker", 550000, 300000, 11000000, 350000, "SO SÁNH TRỰC QUAN · RQ1 & RQ2", 1300, True, "006F69")
        + textbox(3, "Title", 550000, 640000, 11000000, 600000, "Nhiễu học lại theo bậc và 27 ô hiệu chuẩn A1 trên E3", 2500, True, "173249")
        + picture(4, "NoiseChart", "rId2", 420000, 1450000, 5600000, 4050000)
        + picture(5, "CalibChart", "rId3", 6170000, 1450000, 5600000, 4050000)
        + textbox(
            6,
            "Caption",
            420000,
            5680000,
            11350000,
            800000,
            "Trái: WN18RR gộp đảo chiều (0/16 khối giảm). Phải: 9/9 ô học lại đạt; cả 4 ô CLEAR_FAIL thuộc RELATION S1 khi tăng trưởng 10%.",
            1350,
            False,
            "435E70",
        )
    )

    # Slide 14: Post-hoc diagnostics & threats
    s14 = (
        textbox(2, "Kicker", 550000, 300000, 11000000, 350000, "PHÂN TÍCH HẬU NGHIỆM & NGUY CƠ HỢP LỆ", 1300, True, "006F69")
        + textbox(3, "Title", 550000, 640000, 11000000, 600000, "Vì sao RELATION trượt và WN18RR đảo chiều? (Không nhân quả)", 2400, True, "173249")
        + picture(4, "MechChart", "rId2", 420000, 1450000, 6500000, 4200000)
        + textbox(
            5,
            "Bullets",
            7150000,
            1500000,
            4650000,
            4700000,
            "Hậu nghiệm (không suy luận nhân quả):\n"
            "• RELATION ≥6 ngẫu nhiên: δ tăng 4,61× (0,00160→0,00739) trong khi Q95 chỉ 0,00464→0,00437.\n"
            "• Giữ Q95 học lại vẫn báo 21,74% (17,15/17,77 pp từ δ).\n"
            "• WN18RR: tách d=u và d>u phục hồi 16/16 khối giảm ở cả hai tầng (nghịch lý Simpson).\n\n"
            "Nguy cơ hợp lệ & tồn đọng:\n"
            "• G2 chờ 54 đơn vị chấm kép.\n"
            "• M2-B1-001 (6_positive lịch sử B1); 7 ô fail nằm ở cal/*.\n"
            "• P35B-NUM-01 (FP64 mô phỏng ≤ 2,09e-8, không đổi cờ).\n"
            "• G3 chưa được chứng nhận.",
            1350,
            False,
            "173249",
        )
    )

    entries["ppt/slides/slide12.xml"] = wrap_slide(s12)
    entries["ppt/slides/_rels/slide12.xml.rels"] = slide_rels([])
    entries["ppt/slides/slide13.xml"] = wrap_slide(s13)
    entries["ppt/slides/_rels/slide13.xml.rels"] = slide_rels(
        [("rId2", "/ppt/media/p6_e3_noise.png"), ("rId3", "/ppt/media/p6_e3_calib.png")]
    )
    entries["ppt/slides/slide14.xml"] = wrap_slide(s14)
    entries["ppt/slides/_rels/slide14.xml.rels"] = slide_rels([("rId2", "/ppt/media/p6_e3_mech.png")])

    # Register in [Content_Types].xml
    ct_text = entries["[Content_Types].xml"].decode("utf-8-sig")
    insert_ct = "".join(
        f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="{CT_SLIDE}" />'
        for i in (12, 13, 14)
    )
    ct_text = ct_text.replace("</Types>", insert_ct + "</Types>")
    entries["[Content_Types].xml"] = ct_text.encode("utf8")

    # Register in ppt/_rels/presentation.xml.rels
    pr_text = entries["ppt/_rels/presentation.xml.rels"].decode("utf-8-sig")
    insert_pr = "".join(
        f'<Relationship Type="{REL_SLIDE}" Target="/ppt/slides/slide{i}.xml" Id="Rp6slide{i}" />'
        for i in (12, 13, 14)
    )
    pr_text = pr_text.replace("</Relationships>", insert_pr + "</Relationships>")
    entries["ppt/_rels/presentation.xml.rels"] = pr_text.encode("utf8")

    # Register in ppt/presentation.xml
    p_text = entries["ppt/presentation.xml"].decode("utf-8-sig")
    insert_p = "".join(
        f'<p:sldId id="{266 + idx}" r:id="Rp6slide{i}" xmlns:r="{NS_R}" />'
        for idx, i in enumerate((12, 13, 14))
    )
    p_text = p_text.replace("</p:sldIdLst>", insert_p + "</p:sldIdLst>")
    entries["ppt/presentation.xml"] = p_text.encode("utf8")

    with zipfile.ZipFile(PPTX, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zout.writestr(name, data)

    # Validate every XML parses cleanly
    with zipfile.ZipFile(PPTX, "r") as zchk:
        xml_count = 0
        for name in zchk.namelist():
            if name.endswith(".xml") or name.endswith(".rels"):
                ET.fromstring(zchk.read(name))
                xml_count += 1
        slides = sorted(n for n in zchk.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
    print(f"OK updated {PPTX.relative_to(ROOT)}: {len(slides)} slides, {xml_count} XML parts validated.")


if __name__ == "__main__":
    main()
