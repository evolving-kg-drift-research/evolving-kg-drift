// P3.4b CUDA C++ FP64 kernels (Option C: 256 reps full matrix, 82 drift configs, 6 methods).
// Appended read-only to M2-P3C/kernels.cu + M2-P33/p33.cu + M2-P34A/p34a.cu.
// Strictly preserves FP64 flags, Philox4x32-10, 0.5 tie weight, and zero-leakage centering.

#define Z75 0.6744897501960817

__device__ __forceinline__ double sorted_q_lin(const double *sorted, int len, double q) {
    double pos = q * (double)(len - 1);
    int lo = (int)pos;
    int hi = (lo + 1 < len) ? (lo + 1) : lo;
    double frac = pos - (double)lo;
    return sorted[lo] + frac * (sorted[hi] - sorted[lo]);
}

__device__ void block_q25_q50_buf(double *buf, const double *src, int len, double &q25, double &q50) {
    int tid = threadIdx.x;
    int p2 = 1;
    while (p2 < len) p2 <<= 1;
    for (int i = tid; i < len; i += BLOCK_SIZE) buf[i] = src[i];
    for (int i = tid + len; i < p2; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, p2);
    q25 = sorted_q_lin(buf, len, 0.25);
    q50 = sorted_q_lin(buf, len, 0.50);
    __syncthreads();
}

// -----------------------------------------------------------------------------
// Kernel 1: Generate data, fit EB_group + EB_smyth + 6 LOO-6 crits,
// pre-sort drift selection cutoffs, and evaluate 0% null.
// scene: 0=none, 3=local, 4=interaction, 5=global
// arm:   0=C0E0(none), 1=C0E1(forced eval shock), 2=natural
// -----------------------------------------------------------------------------
extern "C" __global__ __launch_bounds__(256, 2) void p34b_gen_cal(
    const double *params,        // [batch, 5*n + 2]
    const int *bucket,           // [n]
    const int *k_table,          // [9, 3] exact drifted counts per (frac_idx, bucket)
    double *work,                // [batch*48, 26*n]
    double *dev_crits,           // [batch*48, 6]
    double *dev_cuts,            // [batch*48, 3, 9]
    int *out_null_hits,          // [batch*48, 6, 3]
    unsigned char *out_hflags,   // [batch*48, 6, n2]
    double *out_null_bfeat,      // [batch*48, 7]
    int *out_clip,               // [batch*48]
    int n0, int n1, int n2,
    int scene, int arm, int g, int start, unsigned int seed, double v0
) {
    __shared__ double buf[4096];
    __shared__ double red[BLOCK_SIZE];
    __shared__ double bg[7], phi[7], width[7], offset;
    __shared__ int event[7];
    __shared__ double crits[6];
    __shared__ double s_med_all, s_med_b[3], s_cadapt;

    int t = threadIdx.x;
    int id = blockIdx.x;
    int blk = id % 48;
    int r = id / 48;
    int n = n0 + n1 + n2;
    int sort_n = (6 * n <= 2048) ? 2048 : 4096;
    int b_base[3] = {0, n0, n0 + n1};
    int b_len[3] = {n0, n1, n2};

    const double *x = params + (size_t)r * (5 * n + 2);
    const double *mu = x + n;
    const double *v = mu + n;
    const double *h = v + n;
    const double *theta = h + n;
    double mx = theta[n];
    double sxx = theta[n + 1];

    double *wp = work + (size_t)id * (26 * n);
    double *y = wp;                  // [6*n]
    double *ev = y + 6 * n;          // [n]
    double *u = ev + n;              // [n]
    double *var = u + n;             // [n]
    double *vv = var + n;            // [n]
    double *m_tmp = vv + n;          // [n]
    double *sd_tmp = m_tmp + n;      // [n]
    double *raw_z = sd_tmp + n;      // [6*n]
    double *q_grp = raw_z + 6 * n;   // [n]   (18n)
    double *m_smy = q_grp + n;       // [n]   (19n)
    double *sd_smy = m_smy + n;      // [n]   (20n)
    double *z_eval = sd_smy + n;     // [n]   (21n)
    double *u_key = z_eval + n;      // [n]   (22n)

    unsigned int k0 = seed ^ ((unsigned int)g * 2654435761u) ^ 0x511C0000u;
    unsigned int k1 = ((unsigned int)(r + start) * 2246822519u) ^ ((unsigned int)blk * 3266489917u) ^ 0xB034B001u;

    if (t == 0) {
        unsigned int a, c, d, f;
        philox4x32_10(0u, 0u, 0u, 0u, k0, k1, a, c, d, f);
        offset = sqrt(0.1 * v0) * std_normal_single(a, c);
        for (int j = 0; j < 7; ++j) {
            philox4x32_10((unsigned int)(j + 1), 1u, 0u, 0u, k0, k1, a, c, d, f);
            bg[j] = std_normal_single(a, c);
            phi[j] = u01_open(f);
            width[j] = (scene == 5) ? 1.0 : draw_beta_15_25((unsigned int)(j + 1), 3u, 0u, 0u, k0, k1);
            if (scene == 0 || arm == 0) event[j] = 0;
            else if (arm == 1) event[j] = (j == 6);
            else event[j] = (u01_open(d) < ((scene == 5) ? 0.02 : 0.08)) ? 1 : 0;
        }
    }
    __syncthreads();

    int clipped = 0;
    bool has_shock = (scene != 0);
    double p_marg = (scene == 5) ? 0.02 : 0.03;
    double inv_sd_p = 1.0 / sqrt(p_marg * (1.0 - p_marg));
    double sqrt02 = sqrt(0.2);
    double sqrt08 = sqrt(0.8);
    double inv_sqrt2 = 0.70710678118654752440;

    for (int i = t; i < n; i += BLOCK_SIZE) {
        int bi = bucket[i];
        double rho = (bi == 0) ? 0.20 : ((bi == 1) ? 0.35 : 0.70);
        if (scene == 4) rho += 0.19 * (erfc(-h[i] * inv_sqrt2) - 1.0);
        double vi = v[i] * exp(0.55 * h[i] - 0.5 * 0.55 * 0.55);
        double sc_c = sqrt(vi * rho);
        double sc_e = sqrt(vi * (1.0 - rho));
        for (int j = 0; j < 7; ++j) {
            unsigned int a, c, d, f;
            philox4x32_10((unsigned int)i, (unsigned int)j, 20u, 0u, k0, k1, a, c, d, f);
            double c_term = bg[j];
            if (has_shock) {
                int hit = event[j] && (circ_dist(theta[i], phi[j]) <= 0.5 * width[j]);
                double z = ((double)hit - p_marg) * inv_sd_p;
                c_term = sqrt02 * bg[j] + sqrt08 * z;
            }
            double val = mu[i] + offset + sc_c * c_term + sc_e * std_normal_single(a, c);
            if (val < LOG_L) { val = LOG_L; ++clipped; }
            else if (val > LOG_U) { val = LOG_U; ++clipped; }
            if (j < 6) y[i * 6 + j] = val;
            else ev[i] = val;
        }
        unsigned int ka, kb, kc, kd;
        philox4x32_10((unsigned int)i, 99u, 30u, 0u, k0, k1, ka, kb, kc, kd);
        u_key[i] = u01_open(ka) + (double)i * 1e-15;
    }
    double tot_clip = block_sum((double)clipped, red);
    if (t == 0) out_clip[id] = (int)tot_clip;
    __syncthreads();

    int rank = (int)ceil(0.95 * (double)(6 * n + 1)) - 1;

    // 1. EB_group (mode=1)
    for (int j = 0; j < 6; ++j) {
        fit_eb_pass(y, x, bucket, n, n0, n1, n2, j, 1, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
        for (int i = t; i < n; i += BLOCK_SIZE) buf[j * n + i] = (y[6 * i + j] - m_tmp[i]) / sd_tmp[i];
        __syncthreads();
    }
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[0] = buf[rank];
    __syncthreads();
    fit_eb_pass(y, x, bucket, n, n0, n1, n2, -1, 1, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
    for (int i = t; i < n; i += BLOCK_SIZE) q_grp[i] = m_tmp[i] + crits[0] * sd_tmp[i];
    __syncthreads();

    // 2. EB_smyth (mode=4) LOO-6 z_ij -> raw_z[6*n]
    for (int j = 0; j < 6; ++j) {
        fit_eb_pass(y, x, bucket, n, n0, n1, n2, j, 4, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
        for (int i = t; i < n; i += BLOCK_SIZE) raw_z[j * n + i] = (y[6 * i + j] - m_tmp[i]) / sd_tmp[i];
        __syncthreads();
    }
    fit_eb_pass(y, x, bucket, n, n0, n1, n2, -1, 4, mx, sxx, u, var, vv, m_smy, sd_smy, red);

    // crits[1]: EB_smyth
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = raw_z[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[1] = buf[rank];
    __syncthreads();

    // Compute per-pair (j=0..5) global Q25/Q50 and low-bucket Q50 once,
    // save centered values into y[6*n] (safe to reuse after fit_eb_pass!).
    // crits[2]: EB_med (Q50 all)
    // crits[5]: EB_adaptive (min(Q50, Q25 + Z75))
    for (int j = 0; j < 6; ++j) {
        double q25, q50;
        block_q25_q50_buf(buf, raw_z + j * n, n, q25, q50);
        double cad = fmin(q50, q25 + Z75);
        for (int i = t; i < n; i += BLOCK_SIZE) {
            y[j * n + i] = raw_z[j * n + i] - q50;
            // Temporarily stash EB_adaptive in z_eval? Only 1 pair at a time -> stash in dev/u!
        }
        if (t == 0) {
            // reuse m_tmp[0..5] and sd_tmp[0..5] to stash per-pair q50 and cad!
            m_tmp[j] = q50;
            sd_tmp[j] = cad;
        }
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[2] = buf[rank];
    __syncthreads();

    // crits[5]: EB_adaptive
    for (int j = 0; j < 6; ++j) {
        double cad = sd_tmp[j];
        for (int i = t; i < n; i += BLOCK_SIZE) y[j * n + i] = raw_z[j * n + i] - cad;
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[5] = buf[rank];
    __syncthreads();

    // crits[3]: EB_bmed (within-bucket Q50) and stash mb0 into m_tmp[j] for EB_lowmed
    for (int j = 0; j < 6; ++j) {
        double mb0 = block_median_buf(buf, raw_z + j * n + b_base[0], b_len[0]);
        double mb1 = block_median_buf(buf, raw_z + j * n + b_base[1], b_len[1]);
        double mb2 = block_median_buf(buf, raw_z + j * n + b_base[2], b_len[2]);
        for (int i = t; i < n; i += BLOCK_SIZE) {
            int bi = bucket[i];
            double mb = (bi == 0) ? mb0 : ((bi == 1) ? mb1 : mb2);
            y[j * n + i] = raw_z[j * n + i] - mb;
        }
        if (t == 0) m_tmp[j] = mb0;
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[3] = buf[rank];
    __syncthreads();

    // crits[4]: EB_lowmed (anchored to bucket 0 median for all entities)
    for (int j = 0; j < 6; ++j) {
        double mb0 = m_tmp[j];
        for (int i = t; i < n; i += BLOCK_SIZE) y[j * n + i] = raw_z[j * n + i] - mb0;
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[4] = buf[rank];
    __syncthreads();

    if (t < 6) dev_crits[id * 6 + t] = crits[t];
    __syncthreads();

    // Pre-sort u_key per bucket ONCE and save all 9 fraction cutoffs
    for (int bi = 0; bi < 3; ++bi) {
        int len = b_len[bi];
        int base = b_base[bi];
        int p2 = 1;
        while (p2 < len) p2 <<= 1;
        for (int i = t; i < len; i += BLOCK_SIZE) buf[i] = u_key[base + i];
        for (int i = t + len; i < p2; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
        __syncthreads();
        bitonic_sort(buf, p2);
        if (t < 9) {
            int k_sel = k_table[t * 3 + bi];
            dev_cuts[(id * 3 + bi) * 9 + t] = buf[k_sel - 1];
        }
        __syncthreads();
    }

    // Evaluate 0% null directly
    for (int i = t; i < n; i += BLOCK_SIZE) {
        z_eval[i] = (ev[i] - m_smy[i]) / sd_smy[i];
    }
    __syncthreads();

    double q25_e, q50_e;
    block_q25_q50_buf(buf, z_eval, n, q25_e, q50_e);
    double mb0_e = block_median_buf(buf, z_eval + b_base[0], b_len[0]);
    double mb1_e = block_median_buf(buf, z_eval + b_base[1], b_len[1]);
    double mb2_e = block_median_buf(buf, z_eval + b_base[2], b_len[2]);
    if (t == 0) {
        s_med_all = q50_e;
        s_cadapt = fmin(q50_e, q25_e + Z75);
        s_med_b[0] = mb0_e;
        s_med_b[1] = mb1_e;
        s_med_b[2] = mb2_e;
    }
    __syncthreads();

    int tail0 = 0, tail2 = 0;
    for (int i = t; i < n; i += BLOCK_SIZE) {
        if (bucket[i] == 0 && z_eval[i] > 2.0) ++tail0;
        else if (bucket[i] == 2 && z_eval[i] > 2.0) ++tail2;
    }
    double st0 = block_sum((double)tail0, red);
    double st2 = block_sum((double)tail2, red);
    if (t == 0) {
        int foff = id * 7;
        out_null_bfeat[foff + 0] = s_med_all;
        out_null_bfeat[foff + 1] = s_med_b[0];
        out_null_bfeat[foff + 2] = s_med_b[2];
        out_null_bfeat[foff + 3] = st0 / (double)n0;
        out_null_bfeat[foff + 4] = st2 / (double)n2;
        out_null_bfeat[foff + 5] = s_med_b[2] - s_med_b[0];
        out_null_bfeat[foff + 6] = s_cadapt;
    }

    for (int meth = 0; meth < 6; ++meth) {
        int fp[3] = {0, 0, 0};
        for (int i = t; i < n; i += BLOCK_SIZE) {
            int bi = bucket[i];
            int flag;
            if (meth == 0) flag = (ev[i] > q_grp[i]) ? 1 : 0;
            else if (meth == 1) flag = (z_eval[i] > crits[1]) ? 1 : 0;
            else if (meth == 2) flag = ((z_eval[i] - s_med_all) > crits[2]) ? 1 : 0;
            else if (meth == 3) flag = ((z_eval[i] - s_med_b[bi]) > crits[3]) ? 1 : 0;
            else if (meth == 4) flag = ((z_eval[i] - s_med_b[0]) > crits[4]) ? 1 : 0;
            else flag = ((z_eval[i] - s_cadapt) > crits[5]) ? 1 : 0;
            fp[bi] += flag;
            if (bi == 2) {
                out_hflags[((size_t)id * 6 + meth) * n2 + (i - n0 - n1)] = (unsigned char)flag;
            }
        }
        double sfp0 = block_sum((double)fp[0], red);
        double sfp1 = block_sum((double)fp[1], red);
        double sfp2 = block_sum((double)fp[2], red);
        if (t == 0) {
            size_t oidx = ((size_t)id * 6 + meth) * 3;
            out_null_hits[oidx + 0] = (int)sfp0;
            out_null_hits[oidx + 1] = (int)sfp1;
            out_null_hits[oidx + 2] = (int)sfp2;
        }
    }
}

// -----------------------------------------------------------------------------
// Kernel 2: Evaluate 27 positive-drift configs (9 fractions x 3 patterns)
// for a single amplitude `dose` (0.10, 0.25, or 0.40).
// pattern: 0=uniform, 1=hub_only, 2=low_only
// -----------------------------------------------------------------------------
extern "C" __global__ __launch_bounds__(256, 2) void p34b_eval_amp(
    const int *bucket,          // [n]
    const int *k_table,         // [9, 3]
    double *work,               // [batch*48, 26*n]
    int *work_mask,             // [batch*48, n]
    const double *dev_crits,    // [batch*48, 6]
    const double *dev_cuts,     // [batch*48, 3, 9]
    double *out_drift_stats,    // [batch*48, 27, 6, 3, 3] (tpr, fpr, auc)
    double *out_block_feat,     // [batch*48, 27, 7]
    int n0, int n1, int n2, double dose
) {
    __shared__ double buf[1024];
    __shared__ int s_mask[1024];
    __shared__ double red[BLOCK_SIZE];
    __shared__ double crits[6];
    __shared__ double s_med_all, s_med_b[3], s_cadapt;
    __shared__ double s_auc_grp[3], s_auc_smy[3];

    int t = threadIdx.x;
    int id = blockIdx.x;
    int n = n0 + n1 + n2;
    int b_base[3] = {0, n0, n0 + n1};
    int b_len[3] = {n0, n1, n2};

    if (t < 6) crits[t] = dev_crits[id * 6 + t];
    __syncthreads();

    double *wp = work + (size_t)id * (26 * n);
    double *ev = wp + 6 * n;
    double *q_grp = wp + 18 * n;
    double *m_smy = wp + 19 * n;
    double *sd_smy = wp + 20 * n;
    double *z_eval = wp + 21 * n;
    double *u_key = wp + 22 * n;
    double *sc_grp = wp + 23 * n;
    double *yd_buf = wp + 24 * n;
    int *mask = work_mask + (size_t)id * n;

    for (int f_idx = 0; f_idx < 9; ++f_idx) {
        double cut_b[3] = {
            dev_cuts[(id * 3 + 0) * 9 + f_idx],
            dev_cuts[(id * 3 + 1) * 9 + f_idx],
            dev_cuts[(id * 3 + 2) * 9 + f_idx],
        };
        for (int pat = 0; pat < 3; ++pat) {
            int cfg = f_idx * 3 + pat;
            int kb[3] = {
                (pat == 1) ? 0 : k_table[f_idx * 3 + 0],
                (pat == 0) ? k_table[f_idx * 3 + 1] : 0,
                (pat == 2) ? 0 : k_table[f_idx * 3 + 2],
            };
            for (int i = t; i < n; i += BLOCK_SIZE) {
                int bi = bucket[i];
                int dm = (kb[bi] > 0 && u_key[i] <= cut_b[bi]) ? 1 : 0;
                mask[i] = dm;
                double yd = dm ? fmin(ev[i] + dose, LOG_U) : ev[i];
                yd_buf[i] = yd;
                sc_grp[i] = yd - q_grp[i];
                z_eval[i] = (yd - m_smy[i]) / sd_smy[i];
            }
            __syncthreads();

            double q25_e, q50_e;
            block_q25_q50_buf(buf, z_eval, n, q25_e, q50_e);
            double mb0_e = block_median_buf(buf, z_eval + b_base[0], b_len[0]);
            double mb1_e = block_median_buf(buf, z_eval + b_base[1], b_len[1]);
            double mb2_e = block_median_buf(buf, z_eval + b_base[2], b_len[2]);
            if (t == 0) {
                s_med_all = q50_e;
                s_cadapt = fmin(q50_e, q25_e + Z75);
                s_med_b[0] = mb0_e;
                s_med_b[1] = mb1_e;
                s_med_b[2] = mb2_e;
            }
            __syncthreads();

            int tail0 = 0, tail2 = 0;
            for (int i = t; i < n; i += BLOCK_SIZE) {
                if (bucket[i] == 0 && z_eval[i] > 2.0) ++tail0;
                else if (bucket[i] == 2 && z_eval[i] > 2.0) ++tail2;
            }
            double st0 = block_sum((double)tail0, red);
            double st2 = block_sum((double)tail2, red);
            if (t == 0) {
                int foff = (id * 27 + cfg) * 7;
                out_block_feat[foff + 0] = s_med_all;
                out_block_feat[foff + 1] = s_med_b[0];
                out_block_feat[foff + 2] = s_med_b[2];
                out_block_feat[foff + 3] = st0 / (double)n0;
                out_block_feat[foff + 4] = st2 / (double)n2;
                out_block_feat[foff + 5] = s_med_b[2] - s_med_b[0];
                out_block_feat[foff + 6] = s_cadapt;
            }

            // Compute exact rank-sum AUROC once per active bucket:
            // EB_group uses sc_grp; all 5 Smyth-based methods share exact within-bucket rank order of z_eval!
            for (int bi = 0; bi < 3; ++bi) {
                int k_b = kb[bi];
                double ag = (k_b > 0) ? ranksum_auroc(sc_grp, mask, b_base[bi], b_len[bi], k_b, buf, s_mask, red) : 0.0;
                double as = (k_b > 0) ? ranksum_auroc(z_eval, mask, b_base[bi], b_len[bi], k_b, buf, s_mask, red) : 0.0;
                if (t == 0) {
                    s_auc_grp[bi] = ag;
                    s_auc_smy[bi] = as;
                }
            }
            __syncthreads();

            for (int meth = 0; meth < 6; ++meth) {
                int tp[3] = {0, 0, 0};
                int fp[3] = {0, 0, 0};
                for (int i = t; i < n; i += BLOCK_SIZE) {
                    int bi = bucket[i];
                    int dm = mask[i];
                    int flag;
                    if (meth == 0) flag = (yd_buf[i] > q_grp[i]) ? 1 : 0;
                    else if (meth == 1) flag = (z_eval[i] > crits[1]) ? 1 : 0;
                    else if (meth == 2) flag = ((z_eval[i] - s_med_all) > crits[2]) ? 1 : 0;
                    else if (meth == 3) flag = ((z_eval[i] - s_med_b[bi]) > crits[3]) ? 1 : 0;
                    else if (meth == 4) flag = ((z_eval[i] - s_med_b[0]) > crits[4]) ? 1 : 0;
                    else flag = ((z_eval[i] - s_cadapt) > crits[5]) ? 1 : 0;
                    if (dm) tp[bi] += flag;
                    else fp[bi] += flag;
                }
                double stp0 = block_sum((double)tp[0], red);
                double stp1 = block_sum((double)tp[1], red);
                double stp2 = block_sum((double)tp[2], red);
                double sfp0 = block_sum((double)fp[0], red);
                double sfp1 = block_sum((double)fp[1], red);
                double sfp2 = block_sum((double)fp[2], red);
                if (t == 0) {
                    double stp_arr[3] = {stp0, stp1, stp2};
                    double sfp_arr[3] = {sfp0, sfp1, sfp2};
                    for (int bi = 0; bi < 3; ++bi) {
                        int k_b = kb[bi];
                        int k_c = b_len[bi] - k_b;
                        double tpr = (k_b > 0) ? (stp_arr[bi] / (double)k_b) : 0.0;
                        double fpr = (k_c > 0) ? (sfp_arr[bi] / (double)k_c) : 0.0;
                        double auc = (meth == 0) ? s_auc_grp[bi] : s_auc_smy[bi];
                        size_t oidx = ((((size_t)id * 27 + cfg) * 6 + meth) * 3 + bi) * 3;
                        out_drift_stats[oidx + 0] = tpr;
                        out_drift_stats[oidx + 1] = fpr;
                        out_drift_stats[oidx + 2] = auc;
                    }
                }
            }
        }
    }
}
