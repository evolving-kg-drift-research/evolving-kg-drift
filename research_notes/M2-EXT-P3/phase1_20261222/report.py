"""Render the Vietnamese review document once after numeric and cross-file checks."""

from __future__ import annotations

import csv

from core import LABELS
from locks import DATA, OUT, S, read, sha
from scores import SCALES


def f(x: float | None) -> str:
    return "—" if x is None else f"{x:.4f}"


def interval(x: list | None) -> str:
    return "null" if x is None else "[" + ", ".join(map(f, x)) + "]"


def table(headers: str, rows: list) -> str:
    return "\n".join(
        [
            "|" + headers + "|",
            "|" + "---|" * (headers.count("|") + 1),
            *["|" + "|".join(map(str, r)) + "|" for r in rows],
        ]
    )


def build() -> str:
    score = []
    inside = []
    diag = []
    rank = []
    cluster = []
    uncertainty = []
    pair = []
    rel = []
    old = []
    vif = []
    cases = []
    deff = []
    for ds in DATA:
        s = read(OUT / f"{ds}_scores.json")
        h = read(OUT / f"{ds}_relations.json")
        p = read(OUT / f"{ds}_pairs_v2.json")
        v = read(OUT / f"{ds}_diagnostics.json")
        with (OUT / f"{ds}_ranks.csv").open(encoding="utf-8") as stream:
            traces = list(csv.DictReader(stream))
        for k, meta in [("G0", p["cluster"]), ("eval", s["cluster"])]:
            cluster.append(
                [
                    ds,
                    k,
                    meta["K"],
                    round(meta["K_eff"], 1),
                    "/".join(f"{q:g}" for q in meta["sizes"]),
                    meta["edges"],
                    f"{meta['cut']:.2%}",
                ]
            )
        x = v["design"]["summary"]["vif"]
        vif.append(
            [
                ds,
                *[
                    f(x[k])
                    for k in [
                        "log_d",
                        "log_u",
                        "repeat_ratio",
                        "repeat",
                        "mean_log_nei",
                        "median_log_nei",
                        "log_nr",
                        "HHI",
                        "mean_log_freq",
                        "head_share",
                    ]
                ],
                v["design"]["DNR"]["condition_xtx"],
                f(v["design"]["R"]["condition_ridge"]),
            ]
        )
        for fam, groups in h["channels"].items():
            c = p["channels"][fam]
            e = c["contrast_edge"]
            pair.append(
                [
                    ds,
                    fam,
                    f(c["single"]["pearson"]),
                    f(c["recip_same"]["pearson"]),
                    f(e["pearson"]),
                    interval(e["block"]["ci95"]),
                    f(e["spearman"]),
                    f"{e['covariance']:.3g}",
                    f(c["contrast_hop2_high"]["pearson"]),
                    f(c["contrast_far_shared_rel"]["pearson"]),
                ]
            )
            one = groups["groups"]["6+/one"]
            d = one["D"]
            multi = groups["groups"]["6+/multi"]
            rel.append(
                [
                    ds,
                    fam,
                    f(d["shift"]["spearman"]),
                    interval(d["spearman_ci"]["block"]["ci95"]),
                    interval(d["spearman_ci"]["ego"]["ci95"]),
                    f(multi["D"]["shift"]["spearman"]),
                    f(one["DNR"]["shift"]["spearman"]),
                    f(d["shift"]["slope"]),
                    f(one["shift"]["mean"]),
                ]
            )
            if fam == "random":
                old.append(
                    [
                        ds,
                        one["n"],
                        f"{one['old_fp']}/{one['old_trials']}",
                        d["eval_n"],
                        f"{d['fp']}/{d['trials']}",
                        f"{one['DNR']['fp']}/{d['trials']}",
                        f(one["loop_rate"]),
                        f(one["repeat_rate"]),
                        f(one["md_le10_rate"]),
                        f(d["residual"]["sd"]),
                        f(multi["D"]["residual"]["sd"]),
                    ]
                )
                if ds == "FACT":
                    for line in sorted(groups["by_relation"], key=lambda r: -r["n"]):
                        cases.append(
                            [
                                line["relation"],
                                line["n"],
                                line["eval_n"],
                                line["loop"],
                                line["low_md"],
                                f(line["shift"]),
                                line["old_fp"],
                                line["D"],
                                line["DNR"],
                            ]
                        )
        for fam in ("random", "degree"):
            arms = s["families"][fam]
            cells = arms["DNR"]["cells"]
            main = cells["all"]

            def auc(arm: str, key: str, arms: dict = arms) -> float:
                return arms[arm]["cells"]["all"][key]["auroc"]["value"]

            score.append(
                [
                    ds,
                    fam,
                    main["raw"]["positives"],
                    f(auc("D", "raw")),
                    f(auc("D", "resid")),
                    f(auc("DNR", "resid")),
                    *[f(auc(a, "margin_add")) for a in ("D", "DN", "DR", "DNR")],
                    *[f(main[key]["auroc"]["diff_D"]) for key in SCALES[2:]],
                ]
            )
            keys = v["adjustments"][fam]["DNR"]
            inside.append(
                [
                    ds,
                    fam,
                    *[f(cells[b]["margin_add"]["auroc"]["diff_D"]) for b in LABELS],
                    *[f(keys[b]["diff_abs"]) for b in LABELS],
                ]
            )
            q = keys["all"]
            diag.append(
                [
                    ds,
                    fam,
                    f(q["degree"]["spearman"]),
                    *[
                        f(q[k][m])
                        for k in ["label", "amplitude"]
                        for m in ["spearman", "kendall", "partial"]
                    ],
                ]
            )
            u = main["margin_add"]["auroc"]
            ci = u["diff_uncertainty"]
            uncertainty.append(
                [
                    ds,
                    fam,
                    interval(ci["block"]["ci95"]),
                    ci["ego"]["support"],
                    ci["ego"]["n_defined"],
                    interval(ci["ego"]["ci95"]),
                    f(ci["max_se"]),
                    "/".join(map(f, u["diff_loo"])),
                ]
            )
            tr = [
                r
                for r in traces
                if r["family"] == fam
                and r["score"] == "margin_add"
                and r["scope"] == "all"
                and r["arm"] == "DNR"
            ]
            worst = max(tr, key=lambda r: float(r["rank_loss_vs_D"]))
            rank.append(
                [
                    ds,
                    fam,
                    sum(float(r["rank_loss_vs_D"]) > 0 for r in tr),
                    len(tr),
                    worst["entity"],
                    worst["block"],
                    worst["bucket"],
                    worst["rank_loss_vs_D"],
                ]
            )
    for r in read(OUT / "power.json")["table"]:
        deff.append(
            [
                r["dataset"],
                r["family"],
                r["bucket"],
                r["n_pos"],
                r["n_neg"],
                *[
                    f(r[k])
                    for k in (
                        "se_hm",
                        "mde_independent",
                        "mde_paired",
                        "deff_mean",
                        "deff_flag",
                        "mde_mc",
                        "power_mc_05",
                        "sens_mde_up",
                    )
                ],
            ]
        )
    files = [
        (path.name, sha(path))
        for root in (S, OUT)
        for path in sorted(root.iterdir())
        if path.is_file() and path.name not in ("REPORT.md", "manifest.json")
    ]
    tables = dict(
        auc=table(
            "KG|Cơ chế|n+|raw|resid D|resid DNR|D|DN|DR|DNR|Δ cộng|Δ IQR|Δ MAD", score
        ),
        within=table("KG|Cơ chế|Δ 0–2|Δ 3–5|Δ 6+|Diff 0–2|Diff 3–5|Diff 6+", inside),
        vif=table(
            "KG|log d|log u|1−u/d|d>u|mean log|median log|log nr|HHI|log tần suất|head|κ DNR|κ ridge R",
            vif,
        ),
        corr=table(
            "KG|Cơ chế|ρ bậc|ρ Y|τ Y|ρ riêng Y|ρ Δpos|τ Δpos|ρ riêng Δpos", diag
        ),
        ranks=table(
            "KG|Cơ chế|Tụt|Tổng|ID tụt mạnh nhất|Khối|Bậc|Bậc xếp hạng mất", rank
        ),
        cluster=table(
            "KG|Tập|K|K hiệu dụng|min/p50/p95/max|Cạnh xét|Cắt biên", cluster
        ),
        ci=table(
            "KG|Cơ chế|CI khối|K+|B hợp lệ|CI ego|max SE|LOO bỏ 12/13/14/15",
            uncertainty,
        ),
        pairs=table(
            "KG|Nhánh|ρ đơn|ρ đối xứng|Δρ cạnh|CI khối|Δρ Spearman|ΔCov|Δρ J cao|Δρ chung nhãn",
            pair,
        ),
        rel=table(
            "KG|Nhánh|ρs một nhãn|CI khối|CI ego|ρs đa nhãn|ρs một nhãn DNR|β D|Δr TB",
            rel,
        ),
        old=table(
            "KG|ID|FP cũ|ID eval|FP D|FP DNR|Tự nối|Lặp|md≤10|SD D một|SD D đa", old
        ),
        cases=table("Quan hệ FACT|ID|eval|Tự nối|md≤10|Δr TB|FP cũ|FP D|FP DNR", cases),
        power=table(
            "KG|Cơ chế|Bậc|n+|n−|SE|MDE độc lập|MDE ghép|DEFF μ|DEFF cờ|MDE MC|Lực 0,05 MC|MDE nhạy ↑",
            deff,
        ),
        files=table("Tệp|SHA-256", files),
    )
    return TEXT.format(**tables)


TEXT = """# M2-EXT-P3 · Phase 1 — Cạnh chung, vector quan hệ và khả năng định vị drift

**22/12/2026 · Dev · CPU · codex · model=gpt-6.3-astra effort=high**  
**Khuyến nghị hiện tại là NO-GO chạy GPU.** Còn câu hỏi cơ chế đáng kiểm tra bằng can thiệp. Chỉ đề xuất duyệt thiết kế sau khi đóng các điều kiện Gate 1. Phase 2 và P5 đều chưa mở.

**Kết luận.** H1 được ủng hộ ở mức quan sát. Quan hệ giữa phần dư D và dịch chuyển vector quan hệ đạt ngưỡng ở FACT và RELATION, hai KG có chồng lấp. H2a phù hợp cục bộ ở WN18RR. H2b đạt trên FACT degree. Không có một cơ chế giải thích cả ba KG. Trừ DNR làm pinball giảm ở cả sáu tổ hợp, nhưng AUROC biên cộng chỉ tăng ở ba tổ hợp random, giảm ở ba tổ hợp degree. Sai số nền và khả năng xếp hạng đích can thiệp đo hai điều khác nhau.

## 1. H2 — Tách trừ dự báo, hiệu chuẩn và thay đổi thang

Đếm số cặp thắng trong từng khối, hòa tính ½. Cộng số thắng rồi chia tổng số cặp dương–âm cùng khối. Âm gồm mọi ID eval của nhánh âm, kể cả ID có đối ảnh dương ở nhánh can thiệp. Mỗi dòng dùng cùng tập quan sát cho mọi phương pháp. Các cột D, DN, DR, DNR bên dưới là AUROC trên biên cộng. Δ luôn là DNR trừ D. Điểm raw dùng chung cho bốn nhánh. [Bảng đầy đủ](summary.csv) có cả bốn nhánh trên mọi thang và bucket.

{auc}

### H2a — Hấp thụ tín hiệu trong từng bucket

{within}

WN18RR có Diff dương ở cả ba bucket dưới degree, cùng ΔAUROC lần lượt −0,0488, −0,0245, −0,0105. Chỉ 0–2 và 6+ phân biệt được với random theo điều kiện đồng thời Diff > 0 và Δ < −0,01, vì 3–5 cũng giảm ở random. VIF trên 10 cho cả nhóm N và một số tóm tắt R. FACT không bucket nào giảm quá 0,01 dưới degree, dù Diff đều dương. Ở RELATION, 6+ có Diff dương và Δ dưới −0,01 với cả hai cơ chế, nên không đặc hiệu cho degree. Tương quan riêng giữa điều chỉnh và Δpos của degree là −0,4214 trên WN18RR, 0,0373 trên FACT và −0,0221 trên RELATION. Không thấy khuynh hướng dương chung như dự đoán cơ chế mạnh của H2a. Kết quả này không đạt điều kiện bác bỏ H2 toàn phần. Không đồng nhất cộng tuyến với bằng chứng nhân quả.

Diff là chênh trung bình của phần điều chỉnh dự báo DNR trừ D giữa lượt dương và âm trong cùng bucket. Điểm resid, biên cộng, biên chia IQR và biên chia MAD giữ nguyên thứ hạng nội bộ đến 1e-12. Khác biệt của Δ khi chuẩn hóa do đổi thứ tự **giữa** các bucket. Đây là chẩn đoán độ nhạy, không phải tỷ trọng nguyên nhân cộng tính.

### H2b — Đổi thang giữa các bucket

Ở WN18RR degree, IQR chỉ khôi phục 45,8% mức tụt và MAD cũng còn Δ âm. Ở FACT degree, Δ từ −0,03763 lên −0,00583 theo IQR (giảm 84,5%) và −0,00849 theo MAD (77,4%). Đạt điều kiện >75% theo r2, dù không đạt con số minh họa −0,005. Hai bucket trên của FACT đều tăng nội bộ. RELATION degree chuyển từ −0,00709 xuống −0,04887, còn random đảo dấu từ +0,03785 xuống −0,03064. Vì vậy H2b chỉ được ủng hộ ở FACT. Không dùng IQR hay MAD để thay quy tắc đã đăng ký.

### Cộng tuyến và tương quan

{vif}

Dùng VIF tóm tắt trên log(1+d), 8 cột N, 4 cột R đầu, sau khi bỏ cột hằng. Chuẩn hóa theo ID fit. Với ma trận đầy đủ, tổng chỉ báo bậc bằng 1, tổng tỷ phần quan hệ bằng 1 và tỷ phần head bằng tổng các cột head. Cột tham gia phụ thuộc tuyến tính chính xác mang giá trị Inf. Nghịch đảo trên không gian hạng đầy đủ chỉ dùng cho cột còn định danh được. File *_diagnostics.json lưu VIF từng cột, phổ kỳ dị, trị riêng của XᵀX + I và số điều kiện. Ridge λ=1 giữ nguyên trong mô hình dự báo. VIF cao tự nó chưa chứng minh có hấp thụ drift.

{corr}

ρ là Spearman, τ là Kendall b. Tương quan riêng dùng phần dư hồi quy hai vector hạng trên hạng log(1+d) và chỉ báo bucket. Biến bậc khi tự kiểm soát chính nó, biến hằng hoặc mẫu không đủ bậc tự do trả null. Y dùng các lượt eval, Δpos dùng riêng δ can thiệp trừ δ âm cùng ID và khối. Đặc trưng tĩnh tính một lần mỗi ID. JSON ghi riêng ba điều chỉnh DN, DR, DNR so với D, kể cả mọi cột quan hệ có hướng ở all. Nội bộ bucket báo 8 cột N và 4 tóm tắt R.

{ranks}

Các tệp *_ranks.csv ghi khối, ID, điểm, bậc, offset, số âm và độ tụt hạng của từng lượt theo thang, gồm 14/12/10 lượt degree. Hạng 1 đứng đầu. Độ tụt dương nghĩa là mất hạng.

## 2. H1 — Quan sát trên 16 khối âm

### Cặp thực thể

{pairs}

Với WN18RR, chênh Pearson cạnh so với cặp xa không chung quan hệ vượt 0,64 ở cả ba nhánh. FACT qua mốc >0,05 ở retrain và degree nhưng chỉ đạt 0,0485 ở random. RELATION đạt ở degree, không đạt ở retrain và random. H1a được ủng hộ theo CI khối ở ít nhất hai KG trên retrain và degree, chưa đạt nhất quán trên random. Không có CI ego hợp lệ cho hiệu so với cặp xa, vì thế chưa xác nhận được tính bền trên cả hai tầng. Việc vượt ngưỡng không chứng minh cạnh là nguyên nhân.

Từng KG dùng mọi cặp trực tiếp không tự nối, phân loại ưu tiên đối xứng cùng quan hệ, đối xứng khác quan hệ, đa quan hệ cùng hướng rồi cạnh đơn. Tự nối ghi riêng ở mức ID. Lấy không hoàn lại 50.000 cặp cách hai bước, chia gần đều vào Jaccard (0; 0,1], (0,1; 0,3], >0,3 và phân bổ lại nếu thiếu. Lấy 50.000 cặp cách ít nhất ba bước hoặc không liên thông, khớp tần suất cặp bucket của cạnh trực tiếp theo phần dư lớn nhất. Tách có và không chung nhãn. Đối chứng chính cho từng so sánh được tái trọng số từ nhóm xa không chung nhãn về đúng phân bố cặp bucket của nhóm phơi nhiễm. Không ghép bằng kết quả drift. NPZ cặp lưu chỉ số ID theo entities.json, mã tầng, Jaccard láng giềng và nhãn, cosine hồ sơ đếm quan hệ, Pearson, Spearman và hiệp phương sai mẫu.

Mỗi dự báo D hoặc DNR cố định theo ID qua 16 khối, nên trừ nó giữ nguyên hiệp phương sai và tương quan theo thời gian của từng cặp. Kiểm lại trực tiếp với cả hai nhánh. Bootstrap khối tính lại Pearson theo bội số, không cố định tương quan gốc. **Chỉ dùng *_pairs_v2.json** cho CI. Bản *_pairs.json trước sửa đã trừ thêm trung bình theo khối, bị loại khỏi diễn giải. Giữ lại để truy vết. Bản v2 kiểm tra lại toàn bộ mảng NPZ, so trực tiếp 4.096 mẫu kiểm thử với corrcoef. Hệ số Spearman cặp là đối chiếu mô tả.

### Dịch chuyển quan hệ và nhóm bậc 6+

{rel}

Tiêu chí |ρs| ≥0,25 với CI 95% không chứa 0 đạt trên FACT và RELATION ở cả ba nhánh và cả hai tầng. WN18RR không đạt. Vì vậy có tín hiệu quan sát H1b theo tiêu chí 2/3, không thỏa điều kiện bác bỏ H1. Hai KG đạt tiêu chí trùng nhiều ID nên không được xem là hai lần tái lập độc lập. Trên RELATION random, Pearson âm (−0,188) trong khi Spearman dương (0,427). Liên hệ thứ hạng không chứng minh lan truyền tuyến tính. Mọi kết luận nguyên nhân còn cần can thiệp.

Tái tính cả 48 NPZ, 864 mô hình đã lưu. Từng cặp seed so với base dùng Q của Procrustes định tâm trên các ID khác fold, cùng 5 fold E3, kiểm tra rank, trực giao và holdout của crossfit. Vector quan hệ chỉ xoay, không trừ tâm thực thể. Đo 1 − cosine từng quan hệ theo đúng fold của ID, lấy trung vị ba seed rồi trọng số theo tỷ phần đầu mút quan hệ trên G0. *_replay.npz lưu shift theo khối × nhánh × seed × fold × nhãn, norms và Gram cosine trung vị theo seed với base đứng đầu, tiếp theo retrain, random, degree, iv_random, iv_degree. Mảng iv, targets và folds tái dựng phép đối chiếu dương. Hồi quy có intercept trên các lượt ID × khối, xếp hạng lại khi lấy mẫu lặp. β và ρs mặc định dùng phần dư D. Chuẩn gần hằng trong 1e-12 trả null. JSON kèm đối chiếu d>u, d=u, nhóm tự nối và đối xứng.

### FACT một nhãn dưới random

{old}

Xác nhận 946/2.352 (40,22%) dưới random và 996/2.352 dưới degree ở 147 ID theo cờ cũ. P4 random giới hạn còn 39 ID × 4 khối. Cùng mẫu này có 35/156 (22,44%) FP dưới D và 5/156 (3,21%) dưới DNR. Không so 946 với 5 như hiệu quả ghép cặp. Trong eval, trung vị δ âm là 0,0231, Q95 dự báo trung vị D và DNR lần lượt 0,0702 và 0,1185. FP theo khối từ 7/10/10/8 xuống 1/1/1/2.

- Không ID nào có tự nối. Chỉ 1 ID lặp và không tạo FP cũ. Có 140/147 ID với md ≤10, trung vị md bằng 7. Cả 39 ID eval thuộc nhóm này nên không thể tách riêng hiệu ứng md từ eval. Tỷ lệ cờ cũ md thấp 890/2.240, còn md cao 56/112.
- Dư D của nhóm một nhãn phân tán gấp khoảng 4,68 lần nhóm đa nhãn theo SD (0,1670 so với 0,0357). Có dấu hiệu dị phương sai. Tương quan với Δr giảm từ 0,8539 xuống 0,1398 sau DNR. Với chuẩn quan hệ, ρs lần lượt −0,3473 và −0,0204.
- Các quan hệ symptom_of, school_type, time_zones và ranking/list đóng góp 28/35 FP D. Riêng symptom_of có Δr trung bình 0,6635 và 12 FP D. Quan hệ profession chiếm 17 ID, Δr 0,0082 và 0 FP cũ. Tập trung theo nhãn rõ nhưng không phải mọi nhãn bị báo giả đều có Δr cực lớn. Bảng dưới liệt kê toàn bộ nhãn duy nhất.

{cases}

## 3. Độ ổn định và lực kiểm định

{cluster}

Cụm ego rời nhau trên G0, duyệt giảm dần theo cặp bậc và SHA-256 ID. Lấy tối đa 49 láng giềng chưa gán theo hash tăng dần. K hiệu dụng là bình phương tổng kích thước chia tổng bình phương. Mẫu eval tính tỷ lệ cắt trên các cạnh có cả hai đầu trong eval. Tỷ lệ cắt vượt 75% cảnh báo sự phụ thuộc xuyên cụm. Không thay thuật toán hay gộp KG.

{ci}

CI trên là ΔAUROC biên cộng. Liệt kê 256 mẫu khối, bỏ lần lượt khối 12–15 và lưu cả số từng khối cho AUROC, FPR, độ nhạy và pinball. Bốn khối chỉ mô tả ổn định. Với phần âm 16 khối dùng 4.096 mẫu multinomial. Tầng ego dùng default_rng(20261222), 4.096 lần lấy đúng K cụm có hoàn lại. Cộng tử và mẫu theo bội số rồi chia. Với AUROC gán số thắng và số cặp cho cụm của lượt dương, giữ tập âm so sánh của khối cố định. Đây là CI có điều kiện trên tập âm. Với cặp H1 chỉ tính cặp trong cụm. FPR và pinball dùng tổng theo cụm ID âm. Áp dụng chốt K+ của ô P4 cho cả bốn chỉ số. Thiếu 10 cụm dương hoặc dưới 90% mẫu xác định thì CI ego và max SE đều null, gắn UNSTABLE_CLUSTER_SUPPORT. Với H1 thuần âm dùng số cụm có quan sát đóng góp. Không thể tính CI ego cho tương phản với đối chứng xa vì đường qua tâm trong một cụm dài tối đa hai bước. Không suy diễn độ chắc chắn từ CI khối thay cho CI ego thiếu.

Mọi ô theo bucket có dưới 10 cụm dương, nên toàn bộ CI ego của các ô này là null. Ở all, WN18RR random cũng bị chặn với 9 cụm dù có 4.095 mẫu hợp lệ. Trên WN18RR, bỏ một khối bất kỳ vẫn giữ dấu Δ cho cả hai cơ chế. Với FACT degree, bỏ khối 13 làm Δ chuyển dương. RELATION đổi dấu khi bỏ khối 12 ở cả hai cơ chế. 5/6 CI ego toàn cục xác định, riêng FACT random có CI ego và CI khối cùng nằm trên 0. Không coi đây là xác nhận độc lập.

### MDE tại lực 80%, hai phía α=0,05

{power}

Trong 24 ô thực, n+ là 9–15 ở all và **2–7** theo bucket. Không có ô 1 dương trong 18 bucket chính. MDE đơn 0,149–0,193, hiệu hai AUROC độc lập 0,211–0,273, ghép 0,094–0,122. Phân biệt MDE đơn với hiệu độc lập có thêm √2 so với khoảng dự kiến trong r2. Kể đến DEFF, MDE ghép mô phỏng ở all là 0,178–0,528, lớn hơn nhiều so với |Δ| quan sát 0,0036–0,0376. Lực MC cho Δ=0,05 theo bucket chỉ 5,2–13,8%. Mức lực quy hoạch không cho phép xác nhận bằng cách tăng nhẹ số seed. Đây là lý do giới hạn đề xuất Phase 2 vào cơ chế.

Hanley–McNeil tại AUROC 0,90 dùng số lượt thực tế. SE hiệu độc lập bằng √2 lần SE đơn, ghép giả định ρ=0,8 nhân √0,4. Giải số xác suất hai đuôi Gaussian, không cắt MDE ở 1. JSON có độ nhạy khi chỉ dùng số âm của một khối. DEFF đo riêng cho trung bình và cờ E3 từ phương sai tổng qua 16 khối chia tổng phương sai từng ID. Dùng ID eval cho bảng. Monte Carlo 100.000 lượt mỗi ô, xấp xỉ chuẩn cho Δ ghép, nhân phương sai với max(1, DEFF trung bình âm). Đây là đại diện cho phụ thuộc, chưa đo được DEFF riêng của các đích dương hiếm. Độ nhạy dùng nhị thức chính xác hai phía ở mốc quy hoạch 0,5 và độ nhạy D quan sát, lưu MDE tăng và giảm. Dấu — nghĩa là không thể đạt lực yêu cầu. Mô phỏng beta-nhị thức theo số dương từng khối ở mốc 0,5, giới hạn ICC trong [0,1] theo DEFF cờ và hiệu chuẩn ngưỡng rời rạc dưới H0. [Bảng lực](power.csv) và [chi tiết](power.json) nêu cả giả định và giá trị. Không diễn giải ô có 1–2 lượt như kiểm định hợp lệ.

## 4. Quyết định theo r2

- **Gate 0.** Đủ 3 khóa r2, 22 đầu vào, 48 NPZ và 48 receipt đối chiếu E3. Windows đọc Parquet thành công. Chỉ chạy CPU, không huấn luyện.
- **Gate 1.** Chưa đủ điều kiện mở. Nếu duyệt nghiên cứu nguyên nhân, đề xuất WN18RR và FACT, 4 khối RNG mới, seed 13/37/101, FP64, dim 64, 400 epoch. Bảy nhánh Base, Init, Neg, Batch, FullRetrain, Edge-Base, Edge-Retrain cùng edge_keyed. 84 mô hình/KG, tổng 168, khoảng 3,8 giờ RTX 2050 và 2,2 GB NPZ theo r2, chưa đo chi phí băm. Bản tối thiểu 2 khối, 84 mô hình toàn bộ, 1,9 giờ và 1,1 GB chỉ phù hợp kiểm tra kỹ thuật. MDE AUROC không xác định được lực cho hiệu ứng can thiệp cạnh hay H3–H5. Bốn khối dành cho thăm dò độ ổn định, không hứa đạt lực 80%. FACT đa dạng quan hệ, có cụm báo giả rõ, chi phí khoảng một nửa RELATION.
- Chờ nghiệm thu độc lập, chủ sở hữu duyệt ngân sách và RAM/đĩa trống ≥10 GB, parity EXACT_BIT_MATCH trên fixture slot_indexed riêng, kiểm tra swap giữ nguyên bậc vào/ra từng quan hệ, không đổi lân cận đích, không thêm cạnh trùng/tự nối và assert edge_keyed. Kiểm tra khả thi khi loại trừ đích trước khi chốt số cạnh có thể đổi. Chạy thử 20 epoch và giới hạn kernel <1,5 s chỉ sau khi được phép. Tách biệt tỷ số dịch chuyển và tỷ trọng phương sai, chưa tách được init/neg/batch từ E3. Khuyến nghị tách commit .gitattributes và 9 bin DEV-03 theo r2, chưa thực hiện.
- **Gate 2.** Không mở P5. Cần đơn vị/khối hoặc đồ thị mới chưa quan sát, tiền đăng ký độc lập, tối thiểu 20 dương/ô và kiểm tra lực ≥0,80 theo hiệu ứng đích. Kết quả P1–P4 đã được xem trước. Phase 1 là phân tích cơ chế thăm dò trên đồ thị cố định, không có suy luận nhân quả hay xác nhận ngoài mẫu. FACT và RELATION trùng 8.708 ID và 8.351 bộ ba, không độc lập. Ở WN18RR, FACT và RELATION, số cạnh xuyên fold 69.414, 29.387, 46.563 trong §5.2 của r2 khớp fold P2 lưu trong cache. Đếm trực tiếp theo fold E3 dùng cho phép xoay được 69.434, 29.456, 46.745. Cả hai cách chia đều có phụ thuộc xuyên fold. B1 vẫn CLEAR_FAIL chưa chứng nhận, không tham gia phân tích. Không thay Q95 hay SED⁺ chính thức, không thay trạng thái G2/G3.

## 5. Tái lập và kiểm tra

Môi trường Windows, Python 3.12.10, NumPy 2.3.5, SciPy 1.18.1, PyArrow 26.0.1, Ruff 0.15.20. HEAD cf061293b92d2b5525f9273a83cc3cfa8afa4aaf. Working tree đã bẩn trước khi chạy. Git status giới hạn để loại vùng cấm. Không ghi tệp tracked, không đọc vùng khóa. Chỉ tạo nguồn và đầu ra trong hai thư mục được chỉ định. Chỉ tái lập vào đích trống ở bản sao riêng.

Lệnh từ gốc kho trong PowerShell (hai lượt tính cặp thực tế được gọi bằng py -3.12 -B -c với pairs.run cho WN18RR và cho FACT rồi RELATION, sau khi sửa lỗi đã nêu). Lệnh pairs.py bên dưới tạo trực tiếp bản v2 khi tái lập. Tệp cũ bị loại chỉ được giữ lại trong lần chạy này. Cấu hình PYTHONPATH thêm thư mục nguồn khi gọi -c.

~~~powershell
$s='research_notes/M2-EXT-P3/phase1_20261222'
$env:PYTHONPATH='.cache/p2-deps;.cache/p3-deps'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:CUDA_VISIBLE_DEVICES=''
$env:PYTHONIOENCODING='utf-8'
py -3.12 -B $s/locks.py
py -3.12 -B $s/replay.py
py -3.12 -B $s/pairs.py
py -3.12 -B $s/analyze.py
py -3.12 -B $s/summary.py
py -3.12 -B $s/check.py
.venv/Scripts/ruff.exe check --no-cache $s
.venv/Scripts/ruff.exe check --no-cache --select I,B $s
py -3.12 -B $s/report.py
py -3.12 -B $s/manifest.py
py -3.12 -B $s/manifest.py
~~~

Phân vai ID theo ký tự đầu SHA-256 UTF-8, 0–7 fit, 8–b cal, c–f eval, kiểm tra roles.json. Fit duy nhất ID fit × khối 0–7, bỏ cột hằng, chuẩn hóa và ridge trên trung bình 8 khối. Hiệu chuẩn ID cal × khối 8–11 riêng mỗi bucket với ≥100 ID và thống kê thứ tự ceil(0,95(n+1)). IQR và 1,4826 MAD lấy từ cùng phần dư cal với sàn 1e-12. Chỉ chấm P4 trên ID eval × khối 12–15. Phần H1 16 khối là phân tích âm mô tả, có cả ID fit. Không dùng kết quả ấy để sửa đặc trưng hoặc ngưỡng.

**IMPLEMENTED / TESTED / EXECUTED** trên dữ liệu Dev thật. **VERIFIED** chỉ cho đối chiếu số và bất biến đã nêu trong checks.json, không chứng nhận gate. So 3.688 giá trị hữu hạn với p4_bucket.json, sai số lớn nhất 0, và kiểm tổng theo khối của 27 nhóm mỗi nhánh. Đọc lại 2.920 dòng hạng, 459.631 cặp, kiểm 1.716 điều kiện CI, cả hai tệp CSV tổng hợp và JSON. Nhiễu vào eval không làm thay đổi fit/cal, dịch cal thêm 2 chỉ dịch offset thêm 2. Kiểm phân hoạch độc lập, chốt 9/10 cụm, biên 3.686/3.687 mẫu xác định, mẫu số 0, cố định seed và cả hai cấu hình Ruff. Tất cả đều đạt. Đối chiếu hash độc lập trên đĩa thực hiện sau khi tạo manifest.

### SHA-256 nguồn và đầu ra trước khi đóng báo cáo

{files}

Manifest tạo sau cùng chứa SHA-256 báo cáo, tham chiếu và toàn bộ tệp còn lại, không tự băm chính nó. Băm manifest báo riêng khi bàn giao.
"""

if __name__ == "__main__":
    content = build()
    with (OUT / "REPORT.md").open("x", encoding="utf-8", newline="\n") as doc:
        doc.write(content)
