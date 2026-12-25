"""P3.5a concurrent CPU+GPU exact FP64 analysis runner.

Keeps frozen classify.py, run.py, p35a.cu, reference.py, and design.md untouched
so registration.json SHA-256 stays 100% intact.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import os
import shutil
import sys
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

import classify as cl
import experiment as base
import numpy as np
import results as res
import run as r
from gpu_engine import _Buf, _check, _d2h, _h2d, _launch, cu, nvrtc

AN = cl.AN
RAW = cl.RAW
CPU_MODELS = ("BestSingle", "LogReg_L2", "QDA_Reg")
KEY_CFGS = (
    (0, "null_0pct"),
    (1 + 2 * 27 + 1 * 3 + 0, "u_0.40_10pct"),
    (1 + 2 * 27 + 5 * 3 + 0, "u_0.40_40pct"),
    (1 + 2 * 27 + 6 * 3 + 0, "u_0.40_50pct"),
    (1 + 2 * 27 + 8 * 3 + 0, "u_0.40_75pct"),
    (1 + 2 * 27 + 5 * 3 + 1, "hub_0.40_40pct"),
    (1 + 2 * 27 + 5 * 3 + 2, "low_0.40_40pct"),
    (1 + 1 * 27 + 5 * 3 + 0, "u_0.25_40pct"),
    (1 + 0 * 27 + 5 * 3 + 0, "u_0.10_40pct"),
)

RBF_CU = rb"""
extern "C" __global__ void rbf_fill_k(
    const double *X, const double *C, double *K,
    int N, int M, int D, double gamma
) {
    __shared__ double sx[32];
    int i = blockIdx.x;
    if (i >= N) return;
    int t = threadIdx.x;
    const double *xi = X + (size_t)i * D;
    for (int d = t; d < D; d += blockDim.x) sx[d] = xi[d];
    __syncthreads();
    double *ki = K + (size_t)i * M;
    for (int m = t; m < M; m += blockDim.x) {
        const double *cm = C + (size_t)m * D;
        double d2 = 0.0;
        for (int d = 0; d < D; ++d) {
            double diff = sx[d] - cm[d];
            d2 += diff * diff;
        }
        ki[m] = exp(-gamma * d2);
    }
}

extern "C" __global__ void rbf_kkt(
    const double *K, double *A, int N, int M
) {
    __shared__ double sA[32][16];
    __shared__ double sB[32][16];
    int bm = blockIdx.x;
    int bn = blockIdx.y;
    if (bm > bn) return;
    int tx = threadIdx.x;
    int ty = threadIdx.y;
    int m_base = bm * 16;
    int n_base = bn * 16;
    double acc = 0.0;
    for (int i0 = 0; i0 < N; i0 += 32) {
        int lim = (i0 + 32 < N) ? 32 : (N - i0);
        for (int r = ty; r < lim; r += 16) {
            int gm = m_base + tx;
            int gn = n_base + tx;
            sA[r][tx] = (gm < M) ? K[(size_t)(i0 + r) * M + gm] : 0.0;
            sB[r][tx] = (gn < M) ? K[(size_t)(i0 + r) * M + gn] : 0.0;
        }
        __syncthreads();
        for (int r = 0; r < lim; ++r) {
            acc += sA[r][ty] * sB[r][tx];
        }
        __syncthreads();
    }
    int gm = m_base + ty;
    int gn = n_base + tx;
    if (gm < M && gn < M) {
        A[(size_t)gm * M + gn] = acc;
    }
}

extern "C" __global__ void rbf_kty(
    const double *K, const double *y, double *b, int N, int M
) {
    __shared__ double red[256];
    int m = blockIdx.x;
    if (m >= M) return;
    int t = threadIdx.x;
    double acc = 0.0;
    for (int i = t; i < N; i += 256) {
        acc += K[(size_t)i * M + m] * y[i];
    }
    red[t] = acc;
    __syncthreads();
    for (int s = 128; s > 0; s >>= 1) {
        if (t < s) red[t] += red[t + s];
        __syncthreads();
    }
    if (t == 0) b[m] = red[0];
}

extern "C" __global__ void rbf_predict(
    const double *X, const double *C, const double *w, double *out,
    int N, int M, int D, double gamma
) {
    __shared__ double sx[32];
    __shared__ double red[256];
    int i = blockIdx.x;
    if (i >= N) return;
    int t = threadIdx.x;
    const double *xi = X + (size_t)i * D;
    for (int d = t; d < D; d += blockDim.x) sx[d] = xi[d];
    __syncthreads();
    double acc = 0.0;
    for (int m = t; m < M; m += blockDim.x) {
        const double *cm = C + (size_t)m * D;
        double d2 = 0.0;
        for (int d = 0; d < D; ++d) {
            double diff = sx[d] - cm[d];
            d2 += diff * diff;
        }
        acc += exp(-gamma * d2) * w[m];
    }
    red[t] = acc;
    __syncthreads();
    for (int s = 128; s > 0; s >>= 1) {
        if (t < s) red[t] += red[t + s];
        __syncthreads();
    }
    if (t == 0) out[i] = red[0];
}
"""


def _compile_rbf_ptx() -> bytes:
    prog = _check(nvrtc.nvrtcCreateProgram(RBF_CU, b"rbf_fp64.cu", 0, [], []))
    try:
        opts = [
            b"--gpu-architecture=compute_86",
            b"--fmad=false",
            b"--prec-div=true",
            b"--prec-sqrt=true",
            b"--ftz=false",
        ]
        try:
            _check(nvrtc.nvrtcCompileProgram(prog, len(opts), opts))
        except RuntimeError as exc:
            log_sz = _check(nvrtc.nvrtcGetProgramLogSize(prog))
            log = bytearray(log_sz)
            _check(nvrtc.nvrtcGetProgramLog(prog, log))
            raise RuntimeError(log.decode("utf-8", errors="replace")) from exc
        ptx_sz = _check(nvrtc.nvrtcGetPTXSize(prog))
        ptx = bytearray(ptx_sz)
        _check(nvrtc.nvrtcGetPTX(prog, ptx))
        return bytes(ptx)
    finally:
        _check(nvrtc.nvrtcDestroyProgram(prog))


def _launch_2d(fn: Any, gx: int, gy: int, bx: int, by: int, args: list[Any]) -> None:
    arr = [np.asarray(a) for a in args]
    ptrs = np.array([a.ctypes.data for a in arr], dtype=np.uint64)
    _check(cu.cuLaunchKernel(fn, gx, gy, 1, bx, by, 1, 0, 0, ptrs.ctypes.data, 0))


class GpuRbfSession:
    def __init__(self, mod: Any, stack: ExitStack) -> None:
        self.fn_fill_k = _check(cu.cuModuleGetFunction(mod, b"rbf_fill_k"))
        self.fn_kkt = _check(cu.cuModuleGetFunction(mod, b"rbf_kkt"))
        self.fn_kty = _check(cu.cuModuleGetFunction(mod, b"rbf_kty"))
        self.fn_pred = _check(cu.cuModuleGetFunction(mod, b"rbf_predict"))
        self.bufs: dict[str, _Buf] = {}
        self.stack = stack

    def _buf(self, name: str, nbytes: int) -> int:
        b = self.bufs.get(name)
        if b is None:
            b = _Buf(self.stack)
            self.bufs[name] = b
        return b.ensure(nbytes)

    def close(self) -> None:
        for b in self.bufs.values():
            b.free()
        self.bufs.clear()

    def fit_predict(
        self,
        x_tr: np.ndarray,
        y_tr: np.ndarray,
        x_te: np.ndarray,
        n_landmarks: int = 256,
        lam: float = 1e-2,
        chunk: int = 49152,
    ) -> np.ndarray:
        x_tr = np.ascontiguousarray(x_tr, dtype=np.float64)
        y_tr = np.ascontiguousarray(y_tr, dtype=np.float64)
        x_te = np.ascontiguousarray(x_te, dtype=np.float64)
        n_tr, d = x_tr.shape
        gamma = 1.0 / float(d)

        idx0 = np.flatnonzero(y_tr == 0)
        idx1 = np.flatnonzero(y_tr == 1)
        half = n_landmarks // 2
        sel0 = idx0[np.linspace(0, len(idx0) - 1, min(half, len(idx0)), dtype=int)]
        sel1 = idx1[np.linspace(0, len(idx1) - 1, min(half, len(idx1)), dtype=int)]
        centers = np.ascontiguousarray(np.vstack([x_tr[sel0], x_tr[sel1]]), dtype=np.float64)
        m = int(centers.shape[0])

        pc = self._buf("c", centers.nbytes)
        _h2d(pc, centers)

        a_sum = lam * np.eye(m, dtype=np.float64)
        b_sum = np.zeros(m, dtype=np.float64)
        a_tmp = np.zeros((m, m), dtype=np.float64)
        b_tmp = np.zeros(m, dtype=np.float64)
        tiles = (m + 15) // 16

        for i0 in range(0, n_tr, chunk):
            xb = np.ascontiguousarray(x_tr[i0 : i0 + chunk])
            yb = np.ascontiguousarray(y_tr[i0 : i0 + chunk])
            nb = int(xb.shape[0])
            px = self._buf("x", xb.nbytes)
            py = self._buf("y", yb.nbytes)
            pk = self._buf("k", nb * m * 8)
            pa = self._buf("a", m * m * 8)
            pb = self._buf("b", m * 8)
            _h2d(px, xb)
            _h2d(py, yb)
            _launch(
                self.fn_fill_k,
                nb,
                256,
                [np.uint64(px), np.uint64(pc), np.uint64(pk), np.int32(nb), np.int32(m), np.int32(d), np.float64(gamma)],
            )
            _launch_2d(self.fn_kkt, tiles, tiles, 16, 16, [np.uint64(pk), np.uint64(pa), np.int32(nb), np.int32(m)])
            _launch(self.fn_kty, m, 256, [np.uint64(pk), np.uint64(py), np.uint64(pb), np.int32(nb), np.int32(m)])
            _check(cu.cuCtxSynchronize())
            _d2h(pa, a_tmp)
            _d2h(pb, b_tmp)
            a_sum += a_tmp
            b_sum += b_tmp

        iu = np.tril_indices(m, -1)
        a_sum[iu] = a_sum.T[iu]
        w = np.ascontiguousarray(np.linalg.solve(a_sum, b_sum), dtype=np.float64)
        pw = self._buf("w", w.nbytes)
        _h2d(pw, w)

        n_te = int(x_te.shape[0])
        out = np.empty(n_te, dtype=np.float64)
        for i0 in range(0, n_te, chunk):
            xb = np.ascontiguousarray(x_te[i0 : i0 + chunk])
            nb = int(xb.shape[0])
            px = self._buf("x", xb.nbytes)
            po = self._buf("o", nb * 8)
            _h2d(px, xb)
            _launch(
                self.fn_pred,
                nb,
                256,
                [
                    np.uint64(px), np.uint64(pc), np.uint64(pw), np.uint64(po),
                    np.int32(nb), np.int32(m), np.int32(d), np.float64(gamma),
                ],
            )
            _check(cu.cuCtxSynchronize())
            ob = np.empty(nb, dtype=np.float64)
            _d2h(po, ob)
            out[i0 : i0 + nb] = ob
        return out


@contextmanager
def rbf_session() -> Iterator[GpuRbfSession]:
    _check(cu.cuInit(0))
    dev = _check(cu.cuDeviceGet(0))
    ptx = _compile_rbf_ptx()
    with ExitStack() as stack:
        ctx = _check(cu.cuCtxCreate(0, dev))
        stack.callback(lambda: _check(cu.cuCtxDestroy(ctx)))
        mod = _check(cu.cuModuleLoadData(np.frombuffer(ptx, dtype=np.uint8).ctypes.data))
        stack.callback(lambda: _check(cu.cuModuleUnload(mod)))
        sess = GpuRbfSession(mod, stack)
        try:
            yield sess
        finally:
            sess.close()


def self_test_gpu_rbf(gpu_rbf: GpuRbfSession) -> None:
    rng = np.random.default_rng(20351299)
    x_tr = rng.standard_normal((4096, 18))
    y_tr = np.concatenate([np.ones(2048), np.zeros(2048)])
    x_tr[:2048, 0] += 0.4
    x_te = rng.standard_normal((2048, 18))
    x_te[:1024, 0] += 0.4
    xs_tr, xs_te = cl.standardize_fit_apply(x_tr, x_te)
    t0 = time.perf_counter()
    sc_gpu = gpu_rbf.fit_predict(xs_tr, y_tr, xs_te)
    t_gpu = time.perf_counter() - t0
    sc_cpu = cl.fit_predict_rbf_nystrom(xs_tr, y_tr, xs_te)
    diff = float(np.max(np.abs(sc_gpu - sc_cpu)))
    print(f"[RBF-TEST] max_abs_diff={diff:.2e} | GPU(4096x18)={t_gpu:.3f}s", flush=True)
    if diff > 1e-11:
        raise RuntimeError(f"GpuRbfSession mismatch vs CPU: {diff}")


def auroc_presorted(pos_vals: np.ndarray, neg_sorted: np.ndarray) -> float:
    pos = np.sort(pos_vals)
    lo = np.searchsorted(neg_sorted, pos, side="left")
    hi = np.searchsorted(neg_sorted, pos, side="right")
    return float((lo.sum() + 0.5 * (hi - lo).sum()) / (len(pos) * len(neg_sorted)))


def fit_predict_logreg_fast(
    x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray, lam: float = 1e-2
) -> np.ndarray:
    n, d = x_tr.shape
    a_tr = np.empty((n, d + 1), dtype=np.float64)
    a_tr[:, 0] = 1.0
    a_tr[:, 1:] = x_tr
    w = np.zeros(d + 1, dtype=np.float64)
    reg = np.full(d + 1, lam, dtype=np.float64)
    reg[0] = 0.0
    reg_mat = np.diag(reg)
    for _ in range(20):
        z = np.clip(a_tr @ w, -35.0, 35.0)
        p = 1.0 / (1.0 + np.exp(-z))
        wt = np.maximum(p * (1.0 - p), 1e-12)
        grad = a_tr.T @ (p - y_tr) + reg * w
        hess = a_tr.T @ (a_tr * wt[:, None]) + reg_mat
        step = np.linalg.solve(hess, grad)
        w -= step
        if float(np.max(np.abs(step))) < 1e-7:
            break
    return w[0] + x_te @ w[1:]


def fit_predict_qda_fast(
    x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray, shrink: float = 0.05
) -> np.ndarray:
    d = x_tr.shape[1]
    eye = np.eye(d, dtype=np.float64)
    x0 = x_tr[y_tr == 0]
    x1 = x_tr[y_tr == 1]
    mu0 = x0.mean(axis=0)
    mu1 = x1.mean(axis=0)
    s0 = np.atleast_2d((1.0 - shrink) * np.cov(x0, rowvar=False, ddof=1) + shrink * eye)
    s1 = np.atleast_2d((1.0 - shrink) * np.cov(x1, rowvar=False, ddof=1) + shrink * eye)
    _, ld0 = np.linalg.slogdet(s0)
    _, ld1 = np.linalg.slogdet(s1)
    inv_s0 = np.linalg.inv(s0)
    inv_s1 = np.linalg.inv(s1)
    d0 = x_te - mu0
    d1 = x_te - mu1
    q0 = np.sum((d0 @ inv_s0) * d0, axis=1)
    q1 = np.sum((d1 @ inv_s1) * d1, axis=1)
    prior = math.log(max(len(x1), 1) / max(len(x0), 1))
    return 0.5 * (ld0 - ld1 + q0 - q1) + prior


def build_cfg_meta() -> list[tuple[int, float, str, float]]:
    cfg_meta: list[tuple[int, float, str, float]] = [(0, 0.0, "null", 0.0)]
    for ai, amp in enumerate(r.AMPS):
        for fi, frac in enumerate(r.FRACS):
            for pi, pat in enumerate(r.PATS):
                cfg_meta.append((1 + ai * 27 + fi * 3 + pi, amp, pat, frac))
    return cfg_meta


def make_slice_rng(size: int, sc_idx: int) -> np.random.Generator:
    return np.random.default_rng(r.SEED + 777 + size * 100 + sc_idx * 10)


def cpu_slice_worker(
    args: tuple[int, int, str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    size, sc_idx, sc_name = args
    t_sc = time.perf_counter()
    cfg_meta = build_cfg_meta()
    y_rep_1 = np.concatenate([np.ones(384, dtype=np.float64), np.zeros(384, dtype=np.float64)])
    n_tr_b = r.TRAIN_REPS * 8 * 48
    n_te_b = (r.REPS - r.TRAIN_REPS) * 8 * 48
    y_bin_tr = np.concatenate([np.ones(n_tr_b, dtype=np.float64), np.zeros(n_tr_b, dtype=np.float64)])
    y_bin_te = np.concatenate([np.ones(n_te_b, dtype=np.float64), np.zeros(n_te_b, dtype=np.float64)])

    rng = make_slice_rng(size, sc_idx)
    fn = cl.load_none_feats(size)
    tr_flat_81 = fn[: r.TRAIN_REPS].reshape(n_tr_b, 82, r.NFEAT)
    te_flat_81 = fn[r.TRAIN_REPS :].reshape(n_te_b, 82, r.NFEAT)
    pos_sel_pool = rng.integers(0, n_tr_b, size=(81, 600))
    x_pool_pos = np.concatenate(
        [tr_flat_81[pos_sel_pool[ci], ci + 1] for ci in range(81)], axis=0
    ).astype(np.float64)

    with np.load(RAW / f"c0e1_{sc_name}_{size}.npz") as z:
        e1 = z["feats"]
    e1_tr = e1[: r.TRAIN_REPS].reshape(n_tr_b, r.NFEAT)
    e1_te = e1[r.TRAIN_REPS :].reshape(n_te_b, r.NFEAT)
    neg_pool_idx = rng.choice(n_tr_b, size=x_pool_pos.shape[0], replace=False)
    x_pool_neg = e1_tr[neg_pool_idx]

    # Pre-sort negatives ONCE per feature for fast exact single-feature / BestSingle AUROC
    neg_tr_sorted = [np.sort(e1_tr[:, fj]) for fj in range(r.NFEAT)]
    neg_te_sorted = [np.sort(e1_te[:, fj]) for fj in range(r.NFEAT)]

    single_rows: list[dict[str, Any]] = []
    pw_rows: list[dict[str, Any]] = []
    comp_rows: list[dict[str, Any]] = []
    trans_rows: list[dict[str, Any]] = []

    # Protocol 1: Single-feature + Pointwise CPU models
    for cfg_i, amp, pat, frac in cfg_meta:
        pos_tr = tr_flat_81[:, cfg_i].astype(np.float64)
        pos_te = te_flat_81[:, cfg_i].astype(np.float64)

        u_aucs_tr: list[tuple[float, int]] = []
        for fj, fname in enumerate(r.FEAT_NAMES):
            raw_auc = auroc_presorted(pos_te[:, fj], neg_te_sorted[fj])
            single_rows.append(
                dict(
                    scene=sc_name,
                    size=size,
                    cfg=cfg_i,
                    amp=amp,
                    pat=pat,
                    frac=frac,
                    feature=fname,
                    raw_auroc=round(raw_auc, 6),
                    unsigned_auroc=round(max(raw_auc, 1.0 - raw_auc), 6),
                )
            )
            auc_t = auroc_presorted(pos_tr[:, fj], neg_tr_sorted[fj])
            sgn_t = 1 if auc_t >= 0.5 else -1
            u_aucs_tr.append((auc_t if sgn_t == 1 else (1.0 - auc_t), sgn_t))

        x_tr_full = np.vstack([pos_tr, e1_tr])
        x_te_full = np.vstack([pos_te, e1_te])
        xs_tr_full, xs_te_full = cl.standardize_fit_apply(x_tr_full, x_te_full)

        for tier_name, idxs in cl.TIERS.items():
            xt = np.ascontiguousarray(xs_tr_full[:, idxs])
            xe = np.ascontiguousarray(xs_te_full[:, idxs])
            for model in CPU_MODELS:
                meta: dict[str, Any] = {}
                if model == "BestSingle":
                    best_local, best_u, best_sgn = 0, -1.0, 1
                    for li, fj in enumerate(idxs):
                        u_auc, sgn = u_aucs_tr[fj]
                        if u_auc > best_u:
                            best_u, best_local, best_sgn = u_auc, li, sgn
                    sc_te = float(best_sgn) * xe[:, best_local]
                    meta = dict(best_idx=best_local, best_sign=best_sgn)
                elif model == "LogReg_L2":
                    sc_te = fit_predict_logreg_fast(xt, y_bin_tr, xe)
                else:
                    sc_te = fit_predict_qda_fast(xt, y_bin_tr, xe)
                auc = cl.auroc_fast(y_bin_te, sc_te)
                tpr5 = cl.tpr_at_fpr5(y_bin_te, sc_te)
                mcse = cl.rep_mcse_auroc(
                    y_rep_1,
                    sc_te[:n_te_b].reshape(r.REPS - r.TRAIN_REPS, 384),
                    sc_te[n_te_b:].reshape(r.REPS - r.TRAIN_REPS, 384),
                )
                pw_rows.append(
                    dict(
                        scene=sc_name,
                        size=size,
                        cfg=cfg_i,
                        amp=amp,
                        pat=pat,
                        frac=frac,
                        tier=tier_name,
                        model=model,
                        auroc=round(auc, 6),
                        mcse=round(mcse, 6),
                        tpr_at_fpr5=round(tpr5, 6),
                        best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                        best_sign=meta.get("best_sign", ""),
                    )
                )

    # Protocol 2A: Pooled_Unknown
    x_tr_pool = np.vstack([x_pool_pos, x_pool_neg])
    y_tr_pool = np.concatenate([np.ones(len(x_pool_pos)), np.zeros(len(x_pool_pos))])
    pos_te_sel = rng.integers(0, n_te_b, size=(81, 600))
    x_te_pool_pos = np.concatenate(
        [te_flat_81[pos_te_sel[ci], ci + 1] for ci in range(81)], axis=0
    ).astype(np.float64)
    neg_te_sel = rng.choice(n_te_b, size=x_te_pool_pos.shape[0], replace=False)
    x_te_pool = np.vstack([x_te_pool_pos, e1_te[neg_te_sel]])
    y_te_pool = np.concatenate([np.ones(len(x_te_pool_pos)), np.zeros(len(x_te_pool_pos))])

    eval_list_full = [x_te_pool]
    for kc, _ in KEY_CFGS:
        eval_list_full.append(np.vstack([te_flat_81[:, kc].astype(np.float64), e1_te]))
    xe_cat_full = np.vstack(eval_list_full)
    offs = np.cumsum([0, *(len(a) for a in eval_list_full)])
    xs_tr_pool, xs_te_cat = cl.standardize_fit_apply(x_tr_pool, xe_cat_full)

    for tier_name, idxs in cl.TIERS.items():
        xt = np.ascontiguousarray(xs_tr_pool[:, idxs])
        xe_cat = np.ascontiguousarray(xs_te_cat[:, idxs])
        for model in CPU_MODELS:
            meta = {}
            if model == "BestSingle":
                sc_cat, j, sgn = cl.fit_predict_best_single(xt, y_tr_pool, xe_cat)
                meta = dict(best_idx=j, best_sign=sgn)
            elif model == "LogReg_L2":
                sc_cat = fit_predict_logreg_fast(xt, y_tr_pool, xe_cat)
            else:
                sc_cat = fit_predict_qda_fast(xt, y_tr_pool, xe_cat)
            sc_all = sc_cat[offs[0] : offs[1]]
            comp_rows.append(
                dict(
                    scene=sc_name,
                    size=size,
                    eval_slice="pooled_all81",
                    tier=tier_name,
                    model=model,
                    auroc=round(cl.auroc_fast(y_te_pool, sc_all), 6),
                    tpr_at_fpr5=round(cl.tpr_at_fpr5(y_te_pool, sc_all), 6),
                    best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                )
            )
            for ki, (_, kname) in enumerate(KEY_CFGS):
                sc_k = sc_cat[offs[ki + 1] : offs[ki + 2]]
                comp_rows.append(
                    dict(
                        scene=sc_name,
                        size=size,
                        eval_slice=kname,
                        tier=tier_name,
                        model=model,
                        auroc=round(cl.auroc_fast(y_bin_te, sc_k), 6),
                        tpr_at_fpr5=round(cl.tpr_at_fpr5(y_bin_te, sc_k), 6),
                        best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                    )
                )

    # Protocol 2B: Cross-Regime Transfer
    def eval_transfer(task_name: str, tr_cfgs: list[int], te_groups: dict[str, list[int]]) -> None:
        per_cfg_tr = max(1, 48600 // len(tr_cfgs))
        xp = np.concatenate(
            [tr_flat_81[rng.integers(0, n_tr_b, size=per_cfg_tr), ci] for ci in tr_cfgs], axis=0
        ).astype(np.float64)
        xn = e1_tr[rng.choice(n_tr_b, size=len(xp), replace=False)]
        xtr = np.vstack([xp, xn])
        ytr = np.concatenate([np.ones(len(xp)), np.zeros(len(xp))])
        for tslice, te_cfgs in te_groups.items():
            per_cfg_te = max(1, 48600 // len(te_cfgs))
            xep = np.concatenate(
                [te_flat_81[rng.integers(0, n_te_b, size=per_cfg_te), ci] for ci in te_cfgs], axis=0
            ).astype(np.float64)
            xen = e1_te[rng.choice(n_te_b, size=len(xep), replace=False)]
            xte = np.vstack([xep, xen])
            yte = np.concatenate([np.ones(len(xep)), np.zeros(len(xep))])
            xs_tr, xs_te = cl.standardize_fit_apply(xtr, xte)
            for tier_name, idxs in cl.TIERS.items():
                xt_i = np.ascontiguousarray(xs_tr[:, idxs])
                xe_i = np.ascontiguousarray(xs_te[:, idxs])
                for model in CPU_MODELS:
                    meta = {}
                    if model == "BestSingle":
                        sc, j, sgn = cl.fit_predict_best_single(xt_i, ytr, xe_i)
                        meta = dict(best_idx=j, best_sign=sgn)
                    elif model == "LogReg_L2":
                        sc = fit_predict_logreg_fast(xt_i, ytr, xe_i)
                    else:
                        sc = fit_predict_qda_fast(xt_i, ytr, xe_i)
                    trans_rows.append(
                        dict(
                            scene=sc_name,
                            size=size,
                            task=task_name,
                            test_slice=tslice,
                            tier=tier_name,
                            model=model,
                            auroc=round(cl.auroc_fast(yte, sc), 6),
                            tpr_at_fpr5=round(cl.tpr_at_fpr5(yte, sc), 6),
                            best_feature=r.FEAT_NAMES[idxs[meta["best_idx"]]] if "best_idx" in meta else "",
                        )
                    )

    u_cfgs = [c for c, _, p, _ in cfg_meta if p == "uniform"]
    h_cfgs = [c for c, _, p, _ in cfg_meta if p == "hub_only"]
    l_cfgs = [c for c, _, p, _ in cfg_meta if p == "low_only"]
    a40_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.40]
    a25_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.25]
    a10_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.10]

    eval_transfer("Leave_Pattern_Out", u_cfgs, dict(hub_only=h_cfgs, low_only=l_cfgs))
    eval_transfer("Leave_Amp_Out", a40_cfgs, dict(amp_025=a25_cfgs, amp_010=a10_cfgs))

    print(f"[CPU-SLICE] {sc_name:11s} size={size} done in {time.perf_counter()-t_sc:.1f}s", flush=True)
    return single_rows, pw_rows, comp_rows, trans_rows


def gpu_rbf_all_slices(
    gpu_rbf: GpuRbfSession, t0: float
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    cfg_meta = build_cfg_meta()
    y_rep_1 = np.concatenate([np.ones(384, dtype=np.float64), np.zeros(384, dtype=np.float64)])
    n_tr_b = r.TRAIN_REPS * 8 * 48
    n_te_b = (r.REPS - r.TRAIN_REPS) * 8 * 48
    y_bin_tr = np.concatenate([np.ones(n_tr_b, dtype=np.float64), np.zeros(n_tr_b, dtype=np.float64)])
    y_bin_te = np.concatenate([np.ones(n_te_b, dtype=np.float64), np.zeros(n_te_b, dtype=np.float64)])

    pw_rows: list[dict[str, Any]] = []
    comp_rows: list[dict[str, Any]] = []
    trans_rows: list[dict[str, Any]] = []

    for size in r.SIZES:
        fn = cl.load_none_feats(size)
        tr_flat_81 = fn[: r.TRAIN_REPS].reshape(n_tr_b, 82, r.NFEAT)
        te_flat_81 = fn[r.TRAIN_REPS :].reshape(n_te_b, 82, r.NFEAT)

        for sc_idx, sc_name in enumerate(r.SCENES[1:]):
            t_sc = time.perf_counter()
            rng = make_slice_rng(size, sc_idx)
            pos_sel_pool = rng.integers(0, n_tr_b, size=(81, 600))
            x_pool_pos = np.concatenate(
                [tr_flat_81[pos_sel_pool[ci], ci + 1] for ci in range(81)], axis=0
            ).astype(np.float64)

            with np.load(RAW / f"c0e1_{sc_name}_{size}.npz") as z:
                e1 = z["feats"]
            e1_tr = e1[: r.TRAIN_REPS].reshape(n_tr_b, r.NFEAT)
            e1_te = e1[r.TRAIN_REPS :].reshape(n_te_b, r.NFEAT)
            neg_pool_idx = rng.choice(n_tr_b, size=x_pool_pos.shape[0], replace=False)
            x_pool_neg = e1_tr[neg_pool_idx]

            # Pointwise GPU RBF_Kernel across all 82 configs x 3 tiers
            for cfg_i, amp, pat, frac in cfg_meta:
                pos_tr = tr_flat_81[:, cfg_i].astype(np.float64)
                pos_te = te_flat_81[:, cfg_i].astype(np.float64)
                xs_tr_full, xs_te_full = cl.standardize_fit_apply(
                    np.vstack([pos_tr, e1_tr]), np.vstack([pos_te, e1_te])
                )
                for tier_name, idxs in cl.TIERS.items():
                    sc_te = gpu_rbf.fit_predict(xs_tr_full[:, idxs], y_bin_tr, xs_te_full[:, idxs])
                    auc = cl.auroc_fast(y_bin_te, sc_te)
                    tpr5 = cl.tpr_at_fpr5(y_bin_te, sc_te)
                    mcse = cl.rep_mcse_auroc(
                        y_rep_1,
                        sc_te[:n_te_b].reshape(r.REPS - r.TRAIN_REPS, 384),
                        sc_te[n_te_b:].reshape(r.REPS - r.TRAIN_REPS, 384),
                    )
                    pw_rows.append(
                        dict(
                            scene=sc_name,
                            size=size,
                            cfg=cfg_i,
                            amp=amp,
                            pat=pat,
                            frac=frac,
                            tier=tier_name,
                            model="RBF_Kernel",
                            auroc=round(auc, 6),
                            mcse=round(mcse, 6),
                            tpr_at_fpr5=round(tpr5, 6),
                            best_feature="",
                            best_sign="",
                        )
                    )
                if (cfg_i + 1) % 20 == 0 or cfg_i == 81:
                    print(
                        f"[GPU-RBF] {sc_name:11s} s={size} cfg={cfg_i+1:2d}/82 | "
                        f"slice={time.perf_counter()-t_sc:.1f}s | elapsed={time.perf_counter()-t0:.1f}s",
                        flush=True,
                    )

            # Pooled_Unknown
            x_tr_pool = np.vstack([x_pool_pos, x_pool_neg])
            y_tr_pool = np.concatenate([np.ones(len(x_pool_pos)), np.zeros(len(x_pool_pos))])
            pos_te_sel = rng.integers(0, n_te_b, size=(81, 600))
            x_te_pool_pos = np.concatenate(
                [te_flat_81[pos_te_sel[ci], ci + 1] for ci in range(81)], axis=0
            ).astype(np.float64)
            neg_te_sel = rng.choice(n_te_b, size=x_te_pool_pos.shape[0], replace=False)
            x_te_pool = np.vstack([x_te_pool_pos, e1_te[neg_te_sel]])
            y_te_pool = np.concatenate([np.ones(len(x_te_pool_pos)), np.zeros(len(x_te_pool_pos))])
            eval_list_full = [x_te_pool]
            for kc, _ in KEY_CFGS:
                eval_list_full.append(np.vstack([te_flat_81[:, kc].astype(np.float64), e1_te]))
            xe_cat_full = np.vstack(eval_list_full)
            offs = np.cumsum([0, *(len(a) for a in eval_list_full)])
            xs_tr_pool, xs_te_cat = cl.standardize_fit_apply(x_tr_pool, xe_cat_full)
            for tier_name, idxs in cl.TIERS.items():
                sc_cat = gpu_rbf.fit_predict(xs_tr_pool[:, idxs], y_tr_pool, xs_te_cat[:, idxs])
                sc_all = sc_cat[offs[0] : offs[1]]
                comp_rows.append(
                    dict(
                        scene=sc_name,
                        size=size,
                        eval_slice="pooled_all81",
                        tier=tier_name,
                        model="RBF_Kernel",
                        auroc=round(cl.auroc_fast(y_te_pool, sc_all), 6),
                        tpr_at_fpr5=round(cl.tpr_at_fpr5(y_te_pool, sc_all), 6),
                        best_feature="",
                    )
                )
                for ki, (_, kname) in enumerate(KEY_CFGS):
                    sc_k = sc_cat[offs[ki + 1] : offs[ki + 2]]
                    comp_rows.append(
                        dict(
                            scene=sc_name,
                            size=size,
                            eval_slice=kname,
                            tier=tier_name,
                            model="RBF_Kernel",
                            auroc=round(cl.auroc_fast(y_bin_te, sc_k), 6),
                            tpr_at_fpr5=round(cl.tpr_at_fpr5(y_bin_te, sc_k), 6),
                            best_feature="",
                        )
                    )

            # Transfer
            def eval_transfer(task_name: str, tr_cfgs: list[int], te_groups: dict[str, list[int]]) -> None:
                per_cfg_tr = max(1, 48600 // len(tr_cfgs))
                xp = np.concatenate(
                    [tr_flat_81[rng.integers(0, n_tr_b, size=per_cfg_tr), ci] for ci in tr_cfgs], axis=0
                ).astype(np.float64)
                xn = e1_tr[rng.choice(n_tr_b, size=len(xp), replace=False)]
                xtr = np.vstack([xp, xn])
                ytr = np.concatenate([np.ones(len(xp)), np.zeros(len(xp))])
                for tslice, te_cfgs in te_groups.items():
                    per_cfg_te = max(1, 48600 // len(te_cfgs))
                    xep = np.concatenate(
                        [te_flat_81[rng.integers(0, n_te_b, size=per_cfg_te), ci] for ci in te_cfgs], axis=0
                    ).astype(np.float64)
                    xen = e1_te[rng.choice(n_te_b, size=len(xep), replace=False)]
                    xte = np.vstack([xep, xen])
                    yte = np.concatenate([np.ones(len(xep)), np.zeros(len(xep))])
                    xs_tr, xs_te = cl.standardize_fit_apply(xtr, xte)
                    for tier_name, idxs in cl.TIERS.items():
                        sc = gpu_rbf.fit_predict(xs_tr[:, idxs], ytr, xs_te[:, idxs])
                        trans_rows.append(
                            dict(
                                scene=sc_name,
                                size=size,
                                task=task_name,
                                test_slice=tslice,
                                tier=tier_name,
                                model="RBF_Kernel",
                                auroc=round(cl.auroc_fast(yte, sc), 6),
                                tpr_at_fpr5=round(cl.tpr_at_fpr5(yte, sc), 6),
                                best_feature="",
                            )
                        )

            u_cfgs = [c for c, _, p, _ in cfg_meta if p == "uniform"]
            h_cfgs = [c for c, _, p, _ in cfg_meta if p == "hub_only"]
            l_cfgs = [c for c, _, p, _ in cfg_meta if p == "low_only"]
            a40_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.40]
            a25_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.25]
            a10_cfgs = [c for c, a, _, _ in cfg_meta if a == 0.10]

            eval_transfer("Leave_Pattern_Out", u_cfgs, dict(hub_only=h_cfgs, low_only=l_cfgs))
            eval_transfer("Leave_Amp_Out", a40_cfgs, dict(amp_025=a25_cfgs, amp_010=a10_cfgs))

    return pw_rows, comp_rows, trans_rows


def calibration_ref_vec() -> tuple[list[dict[str, Any]], int]:
    rows: list[dict[str, Any]] = []
    n_wilson = 0
    for sc_name in r.SCENES:
        for size in r.SIZES:
            if sc_name == "none":
                chunks = [np.load(RAW / f"cal_none_{size}_c{ch:02d}.npz") for ch in range(r.REPS // r.BATCH)]
                nh = np.concatenate([c["null_hits"] for c in chunks], axis=0)
                hf = np.concatenate([c["hflags"] for c in chunks], axis=0)
                for c in chunks:
                    c.close()
            else:
                z = np.load(RAW / f"cal_{sc_name}_{size}.npz")
                nh = z["null_hits"]
                hf = z["hflags"]
                z.close()
            counts = np.empty((r.REPS, 8, 3), dtype=np.int32)
            for g in range(8):
                ent = base.make_entity_batch("id", g, 0, 1)
                counts[:, g, 0] = int(ent["n0"])
                counts[:, g, 1] = int(ent["n1"])
                counts[:, g, 2] = size
            for mi, mname in enumerate(r.CAL_METHODS):
                ok, fail, invalid = res.wilson_check(nh[:, :, :, mi, :], counts)
                n_wilson += int(ok.size)
                ok_cells = ok.reshape(r.REPS, 24)
                fail_cells = fail.reshape(r.REPS, 24)
                inv_cells = invalid.reshape(r.REPS, 24)
                all_ok = int(ok_cells.all(axis=1).sum())
                any_fail = int(fail_cells.any(axis=1).sum())
                inside_mean = float(ok_cells.sum(axis=1).mean())
                inv_sum = int(inv_cells.sum())
                hub_fpr = float(hf[:, :, :, mi, :].mean())
                id_r1 = hf[:128, :, :, mi, :].mean(axis=(0, 2)) * 100.0
                id_r2 = hf[128:, :, :, mi, :].mean(axis=(0, 2)) * 100.0
                mse_hub = float(np.mean((id_r1 - 5.0) * (id_r2 - 5.0)))
                rows.append(
                    dict(
                        scene=sc_name,
                        size=size,
                        method=mname,
                        reps=r.REPS,
                        all_ok=all_ok,
                        any_fail=any_fail,
                        inside_mean=round(inside_mean, 4),
                        invalid_cells=inv_sum,
                        hub_fpr=round(hub_fpr, 6),
                        hub_mse_pp2=round(mse_hub, 4),
                    )
                )
    print(f"[CAL] Built {len(rows)} calibration_ref rows ({n_wilson} Wilson 95% CI decisions)", flush=True)
    return rows, n_wilson


def main(token: str) -> None:
    t0 = time.perf_counter()
    receipts = cl.verify_raw(token)
    if AN.exists():
        shutil.rmtree(AN)
    AN.mkdir(parents=True, exist_ok=False)

    cal_rows, n_wilson = calibration_ref_vec()
    cl.write_csv(AN / "calibration_ref.csv", cal_rows)

    tasks = [(size, sc_idx, sc_name) for size in r.SIZES for sc_idx, sc_name in enumerate(r.SCENES[1:])]
    single_rows: list[dict[str, Any]] = []
    pw_rows: list[dict[str, Any]] = []
    comp_rows: list[dict[str, Any]] = []
    trans_rows: list[dict[str, Any]] = []

    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(cpu_slice_worker, t) for t in tasks]
        with rbf_session() as gpu_rbf:
            self_test_gpu_rbf(gpu_rbf)
            g_pw, g_comp, g_trans = gpu_rbf_all_slices(gpu_rbf, t0)
            pw_rows.extend(g_pw)
            comp_rows.extend(g_comp)
            trans_rows.extend(g_trans)
        for fut in futs:
            s_r, p_r, c_r, t_r = fut.result()
            single_rows.extend(s_r)
            pw_rows.extend(p_r)
            comp_rows.extend(c_r)
            trans_rows.extend(t_r)

    sc_ord = {s: i for i, s in enumerate(r.SCENES[1:])}
    tier_ord = {t: i for i, t in enumerate(cl.TIERS)}
    mod_ord = {m: i for i, m in enumerate(cl.MODELS)}
    single_rows.sort(key=lambda x: (x["size"], sc_ord[x["scene"]], x["cfg"], r.FEAT_NAMES.index(x["feature"])))
    pw_rows.sort(key=lambda x: (x["size"], sc_ord[x["scene"]], x["cfg"], tier_ord[x["tier"]], mod_ord[x["model"]]))
    comp_rows.sort(key=lambda x: (x["size"], sc_ord[x["scene"]], x["eval_slice"], tier_ord[x["tier"]], mod_ord[x["model"]]))
    trans_rows.sort(key=lambda x: (x["size"], sc_ord[x["scene"]], x["task"], x["test_slice"], tier_ord[x["tier"]], mod_ord[x["model"]]))

    cl.write_csv(AN / "single_feature_auroc.csv", single_rows)
    cl.write_csv(AN / "pointwise_auroc.csv", pw_rows)
    cl.write_csv(AN / "composite_auroc.csv", comp_rows)
    cl.write_csv(AN / "transfer_auroc.csv", trans_rows)

    reg = json.loads(r.REG.read_bytes())
    art_hashes = {
        p.name: r.sha(p)
        for p in sorted(AN.iterdir())
        if p.is_file() and p.name != "manifest.json"
    }
    manifest = dict(
        experiment_id="P3.5a-IDENTIFIABILITY-20261221",
        status="VERIFIED_SYNTHETIC_ONLY",
        created_at=r.now(),
        git_commit=reg["git"]["commit"],
        dirty_state=reg["git"]["dirty_state"],
        registration_sha256=token,
        seed=r.SEED,
        config_hash=hashlib.sha256(
            json.dumps(reg["config"], sort_keys=True).encode("utf8")
        ).hexdigest(),
        raw_receipts_count=len(receipts),
        wilson_decisions=n_wilson,
        input_hashes=reg["config"]["hashes"],
        artifact_hashes=art_hashes,
        analysis_script_sha256=r.sha(r.D / "analyze.py"),
        notes=(
            "Independent synthetic-only simulation on RTX 2050. "
            "analyze.py keeps frozen classify.py untouched, uses vectorized res.wilson_check, "
            "concurrent 3-worker CPU exact FP64 + strict FP64 GPU Nystrom RBF (verified <= 1e-11 vs CPU). "
            "Zero KG trainings, zero T07/locked_test access, D6-D10 unchanged, G3 uncertified."
        ),
    )
    r.write_json(AN / "manifest.json", manifest)
    print(f"DONE analyze.py in {time.perf_counter()-t0:.2f}s | artifacts={len(art_hashes)}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
