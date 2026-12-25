"""Scope C, Dev only. Build immutable P3 tables and figures from locked summaries."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import matplotlib as mpl
import numpy as np
import scipy
from scipy.stats import t

mpl.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
TIMES = ["T01", "T02", "T05"]
FAMILIES = ["degree", "random"]
LABELS = ["Thiên lệch bậc", "Ngẫu nhiên"]
DEGREES = ["0–2", "3–5", "≥6"]
INK, BLUE, TEAL, RED = "#173249", "#14629a", "#007b71", "#ba4629"
mpl.rcParams.update({"font.size": 11, "text.color": INK, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.edgecolor": "#c7d3db", "svg.hashsalt": "P3",
    "axes.axisbelow": True, "axes.titleweight": "bold", "axes.titlecolor": INK})


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(out: Path, name: str, rows: list[dict]) -> None:
    with (out/name).open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def canvas(title: str, subtitle: str, panels: int, height: float = 5.6) -> tuple:
    fig, axes = plt.subplots(1, panels, figsize=(12, height), squeeze=False)
    fig.text(.025, 1-.38/height, title, fontsize=17, weight="bold")
    fig.text(.025, 1-.72/height, subtitle, fontsize=11, color="#425b70")
    fig.subplots_adjust(left=.12, right=.975, top=1-1.35/height, bottom=.72/height, wspace=.18)
    return fig, axes[0]


def save(fig: plt.Figure, out: Path, stem: str) -> None:
    for ext in ["png", "svg"]:
        fig.savefig(out/f"{stem}.{ext}", dpi=200, metadata={"Date": None} if ext == "svg" else {})
    plt.close(fig)


def stats(v: np.ndarray) -> dict:
    require(len(v) == 16 and np.isfinite(v).all(), "16 complete blocks required")
    q1, median, q3 = np.quantile(v, [.25, .5, .75])
    mean, sd = v.mean(), v.std(ddof=1)
    margin = t.ppf(.975, 15)*sd/4
    return dict(mean=mean, sd=sd, median=median, q1=q1, q3=q3, iqr=q3-q1,
                lo=mean-margin, hi=mean+margin)


def rq1(out: Path, rows: list[dict]) -> None:
    fig, axes = canvas("RQ1   /   Nhiễu học lại trên đồ thị giữ nguyên",
        "Mỗi chấm nhỏ là một khối A1. Hình thoi và thanh ngang biểu diễn trung bình cùng khoảng tin cậy 95%.", 1, 6)
    ax = axes[0]
    results = []
    for i, time in enumerate(TIMES):
        group = [r for r in rows if r["transition"].startswith(time+"->") and
                 r["control"] == "invariant_retrain" and r["bucket"] != "all"]
        values = {(int(r["block"]), r["bucket"]): float(r["delta_mean"]) for r in group}
        require(len(values) == len(group) == 48, time)
        x = np.array([[values[j, f"bucket_{k}"] for j in range(16)] for k in range(3)])
        ordered = int(np.all(np.diff(x, axis=0)<0, axis=0).sum())
        for k, v in enumerate([*x, x[0]-x[2]]):
            d = stats(v)
            results.append(dict(snapshot=time, quantity=["low","middle","hub","low_minus_hub"][k],
                                blocks=16,ordered=ordered,ratio_of_means=x[0].mean()/x[2].mean(),**d))
            if k == 3:
                continue
            y, color = 4*i+k, [BLUE, TEAL, RED][k]
            ax.scatter(v, y+np.linspace(-.25,.25,16), s=20, color=color, alpha=.48)
            ax.errorbar(d["mean"], y, xerr=d["hi"]-d["mean"], fmt="D", color=INK, capsize=5, lw=2)
            ax.text(v.max()+.009, y, f'{d["mean"]:.4f}'.replace(".",","), va="center")
    ax.set(yticks=[4*i+k for i in range(3) for k in range(3)],
           yticklabels=[f"{t}   ·   {k}" for t in TIMES for k in DEGREES],
           ylim=(10.65,-.65), xlim=(0,.37), xlabel="Khoảng cách cosine sau căn chỉnh")
    ax.grid(axis="x",color="#d9e3e9")
    write(out,"rq1.csv",results)
    save(fig,out,"rq1_noise")


def rq2(out: Path, blocks: list[dict], summary: dict, detection: list[dict]) -> None:
    fig, axes = canvas("RQ2   /   Hiệu chuẩn theo bậc và replica",
        "Tỷ lệ vượt Q95 (%) và CI 95%.   Xanh đậm = trong dải     •     Xám = chưa kết luận     •     Cam = trượt rõ", 3, 7.2)
    fig.subplots_adjust(left=.19, wspace=.13)
    entries, effects, positive = [], [], []
    labels = []
    for k, ax in enumerate(axes):
        ax.axvspan(2,9,color="#d7f1e9")
        ax.set(title=f"Bậc {DEGREES[k]}", xlim=(-1,33), ylim=(11.7,-.7), xticks=[0,5,10,15,20,25,30], yticks=[])
        ax.grid(axis="x",color="#dce4e9",lw=.7)
    for i,time in enumerate(TIMES):
        for j,family in enumerate(FAMILIES):
            base = f"{time}/{family}"
            parent, = [r for r in detection if r["transition"].startswith(time+"->") and
                       r["family"] == family and r["stratum"] == "all"]
            positive.append(dict(key=base+"/A1", metric="sens/-1", estimate=parent["sens_q95_mean"],
                lo=parent["sens_q95_ci_low"], hi=parent["sens_q95_ci_high"], verdict=parent["sensitivity_screen"]))
            for rep in "AB":
                prefix = base+"/"+rep
                y = len(labels)
                labels.append(f"{time}   {LABELS[j]}   {rep}")
                for metric in ["sens/-1","sens/2","auc/0","auc/1","auc/2"]:
                    estimate,lo,hi,verdict = summary[prefix+"/"+metric]
                    positive.append(dict(key=prefix+"/B1",metric=metric,estimate=estimate,lo=lo,hi=hi,verdict=verdict))
                for k,ax in enumerate(axes):
                    key = prefix+f"/cal/{k}"
                    rate,lo,hi,status = summary[key]
                    g = [r for r in blocks if (r["t"],r["family"],r["rep"],r["bucket"])==(time,family,rep,str(k))]
                    require(len(g)==16 and {int(r["block"]) for r in g}==set(range(16)), key)
                    hits = sum(int(r["hits"]) for r in g)
                    n = sum(int(r["n"]) for r in g)
                    require(abs(hits/n-rate)<1e-12 and lo<=rate<=hi,key)
                    entries.append(dict(key=key,hits=hits,n=n,rate=rate,lo=lo,hi=hi,status=status))
                    color,symbol={"CLEAR_FAIL":(RED,"X"),"INSIDE":(TEAL,"o"),"INCONCLUSIVE":("#647587","s")}[status]
                    ax.plot([100*lo,100*hi],[y,y],color=color,lw=2)
                    ax.scatter(100*rate,y,color=color,marker=symbol,s=50,zorder=3)
                    ax.text(32.5,y,f"{100*rate:.2f}".replace(".",","),ha="right",va="center",fontsize=9,color=color)
                    if k == 2:
                        hub = g
                    if y in (3,7):
                        ax.axhline(y+.5,color="#c0cfd7")
                for measure, left, right in [("p95_minus_q95","cal_p95","threshold"),
                                            ("post_minus_pre","post","pre"),
                                            ("hub_minus_pool","rate","pooled_rate")]:
                    v = np.array([float(r[left])-float(r[right]) for r in hub])
                    effects.append(dict(key=prefix,measure=measure,positive_blocks=int((v>0).sum()),**stats(v)))
    axes[0].set(yticks=range(12),yticklabels=labels)
    axes[0].tick_params(axis="y",length=0)
    fig.text(.19,.04,"Dải tô nền 2–9%    /    16 khối mỗi ô    /    A và B là hai replica độc lập của B1.",fontsize=10)
    write(out,"rq2_calibration.csv",entries)
    write(out,"rq2_detection.csv",positive)
    write(out,"rq2_contrasts.csv",effects)
    save(fig,out,"rq2_calibration")

    fig, axes = canvas("RQ2   /   Nhóm hub và nền tham chiếu",
        "Chênh lệch ghép cặp trong cùng khối. Chấm và thanh ngang là trung bình và CI 95% mô tả qua 16 khối.",3,6.6)
    fig.subplots_adjust(left=.19,wspace=.2)
    for ax,measure,title,scale in zip(axes,["p95_minus_q95","hub_minus_pool","post_minus_pre"],
            ["P95 hub − Q95 áp dụng","Báo hub − báo nền gộp","Sau xoay − trước xoay"],[1,100,1]):
        ax.axvline(0,color=INK,lw=1)
        ax.set(title=title,ylim=(11.7,-.7),yticks=[],xlabel="Điểm phần trăm" if scale==100 else "Khoảng cách cosine")
        ax.grid(axis="x",color="#dce4e9",lw=.7)
        ax.tick_params(axis="x",labelsize=9)
        for y,r in enumerate([r for r in effects if r["measure"]==measure]):
            ax.errorbar(r["mean"]*scale,y,xerr=(r["hi"]-r["mean"])*scale,fmt="o",color=[BLUE,TEAL,RED][y//4],capsize=3)
            if y in (3,7):
                ax.axhline(y+.5,color="#c0cfd7")
    axes[0].set(yticks=range(12),yticklabels=labels)
    axes[0].tick_params(axis="y",length=0)
    save(fig,out,"rq2_hub")


def main(out: Path) -> None:
    files = {}
    def load(folder: str, name: str) -> list[dict] | dict:
        root = OUT/folder
        manifest = root/"manifest.json"
        p = root/name
        require(sha(p) == json.loads(manifest.read_bytes())["artifacts"]["hashes"][name], name)
        for path in (manifest,p):
            files[path.relative_to(ROOT).as_posix()] = sha(path)
        if name.endswith(".json"):
            return json.loads(p.read_bytes())
        with p.open(encoding="utf-8-sig",newline="") as stream:
            return list(csv.DictReader(stream))

    a1 = load("m2_b51_a1_screening_20261213","neg_control_blocks.csv")
    det = load("m2_b51_a1_closure_20261213","gate2_detection_cis.csv")
    blocks = load("m2_p2_20261220_v1","blocks.csv")
    summary = load("b1_dev_screen_20261215_v1","summary.json")
    require(len(blocks)==576 and summary["screening"]=="CLEAR_FAIL","unexpected study")
    out.mkdir(exist_ok=False,parents=True)
    rq1(out,a1)
    rq2(out,blocks,summary["cells"],det)
    parent = json.loads((OUT/"b1_dev_screen_20261215_v1/manifest.json").read_bytes())
    inputs = {k:parent["inputs"][k] for k in ("snapshot_hash","entity_map_hash","relation_map_hash","query_hash")}
    inputs.update(files=files,data_hash=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),
                  config_hash=sha(Path(__file__)))
    manifest = dict(experiment_id="M2-P3-20261220",protocol_version=parent["protocol_version"],
        git=dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                 dirty_state=bool(subprocess.check_output(["git","status","--short"],cwd=ROOT))),
        inputs=inputs,seed=None,training_seeds=parent["config"]["seeds"],
        environment=dict(python=platform.python_version(),os=platform.platform(),numpy=np.__version__,
                         scipy=scipy.__version__,matplotlib=mpl.__version__),
        hardware=dict(cpu=platform.processor(),ram=None),
        artifacts=dict(hashes={p.name:sha(p) for p in sorted(out.iterdir())}),
        access=dict(state="dev",timestamp=datetime.now(timezone.utc).isoformat(),actor_or_runner="scripts/report_c_p3.py"))
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("new_directory",type=Path)
    main(parser.parse_args().new_directory)
