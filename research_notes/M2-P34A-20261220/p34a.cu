// P3.4a CUDA C++ FP64 optimization kernels on RTX 2050 (sm_86).
// Appended read-only to M2-P3C-20261220/kernels.cu + M2-P33-20261220/p33.cu.
// Strictly preserves FP64 flags, Philox4x32-10, 0.5 tie weight, drift masks, and all 4 estimators.

__device__ void bitonic_sort_kv(double *vals, int *keys, int sort_len) {
    int tid = threadIdx.x;
    for (int k = 2; k <= sort_len; k <<= 1) {
        for (int j = k >> 1; j > 0; j >>= 1) {
            for (int i = tid; i < sort_len; i += BLOCK_SIZE) {
                int ixj = i ^ j;
                if (ixj > i) {
                    bool asc = ((i & k) == 0);
                    double vi = vals[i];
                    double vj = vals[ixj];
                    if ((asc && vi > vj) || (!asc && vi < vj)) {
                        vals[i] = vj;
                        vals[ixj] = vi;
                        int ki = keys[i];
                        keys[i] = keys[ixj];
                        keys[ixj] = ki;
                    }
                }
            }
            __syncthreads();
        }
    }
}

// Exact parallel Mann-Whitney rank-sum AUROC with 0.5 tie weight.
// Bit-for-bit identical to pairwise U / (k_drifted * k_clean) since U is exact in FP64.
__device__ double ranksum_auroc(
    const double *scores, const int *mask, int base, int len, int k_drifted,
    double *s_val, int *s_mask, double *red
) {
    int k_clean = len - k_drifted;
    if (k_drifted <= 0 || k_clean <= 0) return 0.0;
    int tid = threadIdx.x;
    int p2 = 1;
    while (p2 < len) p2 <<= 1;
    for (int i = tid; i < len; i += BLOCK_SIZE) {
        s_val[i] = scores[base + i];
        s_mask[i] = mask[base + i];
    }
    for (int i = tid + len; i < p2; i += BLOCK_SIZE) {
        s_val[i] = DBL_MAX_VAL;
        s_mask[i] = 0;
    }
    __syncthreads();
    bitonic_sort_kv(s_val, s_mask, p2);

    double loc_two_r = 0.0;
    for (int i = tid; i < len; i += BLOCK_SIZE) {
        if (!s_mask[i]) continue;
        double v = s_val[i];
        int l = i;
        while (l > 0 && s_val[l - 1] == v) --l;
        int r = i + 1;
        while (r < len && s_val[r] == v) ++r;
        loc_two_r += (double)(l + r - 1);
    }
    double sum_two_r = block_sum(loc_two_r, red);
    double two_u = sum_two_r - (double)(k_drifted * (k_drifted - 1));
    return (0.5 * two_u) / ((double)k_drifted * (double)k_clean);
}

// Unit test kernel for synthetic tie patterns
extern "C" __global__ void test_ranksum_kernel(
    const double *scores, const int *mask, int len, int k_drifted, double *out_auc
) {
    __shared__ double s_val[1024];
    __shared__ int s_mask[1024];
    __shared__ double red[BLOCK_SIZE];
    double auc = ranksum_auroc(scores, mask, 0, len, k_drifted, s_val, s_mask, red);
    if (threadIdx.x == 0) out_auc[0] = auc;
}

// Shared body for monolithic V1 (P0 only) and V2 (P0 + P1 __launch_bounds__)
__device__ void study34_monolithic_body(
    const double *params,
    const int *bucket,
    const int *k_drift,
    double *work,
    int *work_mask,
    int *out_null_hits,
    unsigned char *out_hflags,
    double *out_drift_stats,
    double *out_block_feat,
    int *out_clip,
    int n0, int n1, int n2,
    int scene, int arm, int g, int start, unsigned int seed, double v0,
    double *buf, int *s_mask, double *red,
    double *bg, double *phi, double *width, double &offset,
    int *event, double *crits, double &s_med_all, double *s_med_b, double *s_cut
) {
    int t = threadIdx.x;
    int id = blockIdx.x;
    int blk = id % 48;
    int r = id / 48;
    int n = n0 + n1 + n2;
    int sort_n = (6 * n <= 2048) ? 2048 : 4096;
    int b_base[3] = {0, n0, n0 + n1};
    int b_len[3] = {n0, n1, n2};

    const double *xp = params + (size_t)r * (5 * n + 2);
    const double *x = xp;
    const double *mu = x + n;
    const double *v = mu + n;
    const double *h = v + n;
    const double *theta = h + n;
    double mx = theta[n];
    double sxx = theta[n + 1];

    double *wp = work + (size_t)id * (24 * n);
    double *y = wp;
    double *ev = y + 6 * n;
    double *u = ev + n;
    double *var = u + n;
    double *vv = var + n;
    double *m_tmp = vv + n;
    double *sd_tmp = m_tmp + n;
    double *raw_z = sd_tmp + n;
    double *q_grp = raw_z + 6 * n;
    double *m_smy = q_grp + n;
    double *sd_smy = m_smy + n;
    double *z_eval = sd_smy + n;
    double *u_key = z_eval + n;
    double *score_buf = u_key + n;
    int *mask = work_mask + (size_t)id * n;

    unsigned int k0 = seed ^ ((unsigned int)g * 2654435761u) ^ 0x511C0000u;
    unsigned int k1 = ((unsigned int)(r + start) * 2246822519u) ^ ((unsigned int)blk * 3266489917u) ^ 0xB031C001u;

    if (t == 0) {
        unsigned int a, c, d, f;
        philox4x32_10(0u, 0u, 0u, 0u, k0, k1, a, c, d, f);
        offset = sqrt(0.1 * v0) * std_normal_single(a, c);
        for (int j = 0; j < 7; ++j) {
            philox4x32_10((unsigned int)(j + 1), 1u, 0u, 0u, k0, k1, a, c, d, f);
            bg[j] = std_normal_single(a, c);
            phi[j] = u01_open(f);
            width[j] = (scene == 5) ? 1.0 : draw_beta_15_25((unsigned int)(j + 1), 3u, 0u, 0u, k0, k1);
            if (arm == 0) event[j] = 0;
            else if (arm == 1) event[j] = (j == 6);
            else event[j] = (u01_open(d) < ((scene == 5) ? 0.02 : 0.08)) ? 1 : 0;
        }
    }
    __syncthreads();

    int clipped = 0;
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
            int hit = event[j] && (circ_dist(theta[i], phi[j]) <= 0.5 * width[j]);
            double z = ((double)hit - p_marg) * inv_sd_p;
            double val = mu[i] + offset + sc_c * (sqrt02 * bg[j] + sqrt08 * z)
                       + sc_e * std_normal_single(a, c);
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

    // Phase 1: EB_group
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

    // Phase 2: EB_smyth + medians
    for (int j = 0; j < 6; ++j) {
        fit_eb_pass(y, x, bucket, n, n0, n1, n2, j, 4, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
        for (int i = t; i < n; i += BLOCK_SIZE) raw_z[j * n + i] = (y[6 * i + j] - m_tmp[i]) / sd_tmp[i];
        __syncthreads();
    }
    fit_eb_pass(y, x, bucket, n, n0, n1, n2, -1, 4, mx, sxx, u, var, vv, m_smy, sd_smy, red);

    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = raw_z[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[1] = buf[rank];
    __syncthreads();

    for (int j = 0; j < 6; ++j) {
        double mj = block_median_buf(buf, raw_z + j * n, n);
        for (int i = t; i < n; i += BLOCK_SIZE) y[j * n + i] = raw_z[j * n + i] - mj;
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[2] = buf[rank];
    __syncthreads();

    for (int j = 0; j < 6; ++j) {
        double mb0 = block_median_buf(buf, raw_z + j * n + b_base[0], b_len[0]);
        double mb1 = block_median_buf(buf, raw_z + j * n + b_base[1], b_len[1]);
        double mb2 = block_median_buf(buf, raw_z + j * n + b_base[2], b_len[2]);
        for (int i = t; i < n; i += BLOCK_SIZE) {
            int bi = bucket[i];
            double mb = (bi == 0) ? mb0 : ((bi == 1) ? mb1 : mb2);
            y[j * n + i] = raw_z[j * n + i] - mb;
        }
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[3] = buf[rank];
    __syncthreads();

    // Phase 3: Drift evaluation with exact rank-sum AUROC
    for (int d_idx = 0; d_idx < 5; ++d_idx) {
        int kb[3] = {
            k_drift[d_idx * 3 + 0],
            k_drift[d_idx * 3 + 1],
            k_drift[d_idx * 3 + 2],
        };
        for (int bi = 0; bi < 3; ++bi) {
            int len = b_len[bi];
            int base = b_base[bi];
            int k_sel = kb[bi];
            if (k_sel <= 0) {
                if (t == 0) s_cut[bi] = -1.0;
                __syncthreads();
            } else {
                int p2 = 1;
                while (p2 < len) p2 <<= 1;
                for (int i = t; i < len; i += BLOCK_SIZE) buf[i] = u_key[base + i];
                for (int i = t + len; i < p2; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
                __syncthreads();
                bitonic_sort(buf, p2);
                if (t == 0) s_cut[bi] = buf[k_sel - 1];
                __syncthreads();
            }
        }
        for (int i = t; i < n; i += BLOCK_SIZE) {
            int bi = bucket[i];
            int dm = (kb[bi] > 0 && u_key[i] <= s_cut[bi]) ? 1 : 0;
            mask[i] = dm;
            double yd = dm ? fmin(ev[i] + 0.40, LOG_U) : ev[i];
            z_eval[i] = (yd - m_smy[i]) / sd_smy[i];
        }
        __syncthreads();

        double m_all = block_median_buf(buf, z_eval, n);
        double m_b0 = block_median_buf(buf, z_eval + b_base[0], b_len[0]);
        double m_b1 = block_median_buf(buf, z_eval + b_base[1], b_len[1]);
        double m_b2 = block_median_buf(buf, z_eval + b_base[2], b_len[2]);
        if (t == 0) {
            s_med_all = m_all;
            s_med_b[0] = m_b0;
            s_med_b[1] = m_b1;
            s_med_b[2] = m_b2;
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
            int foff = (id * 5 + d_idx) * 6;
            out_block_feat[foff + 0] = s_med_all;
            out_block_feat[foff + 1] = s_med_b[0];
            out_block_feat[foff + 2] = s_med_b[2];
            out_block_feat[foff + 3] = st0 / (double)n0;
            out_block_feat[foff + 4] = st2 / (double)n2;
            out_block_feat[foff + 5] = s_med_b[2] - s_med_b[0];
        }
        __syncthreads();

        for (int meth = 0; meth < 4; ++meth) {
            int tp[3] = {0, 0, 0};
            int fp[3] = {0, 0, 0};
            for (int i = t; i < n; i += BLOCK_SIZE) {
                int bi = bucket[i];
                int dm = mask[i];
                double yd = dm ? fmin(ev[i] + 0.40, LOG_U) : ev[i];
                double sc;
                int flag;
                if (meth == 0) {
                    sc = yd - q_grp[i];
                    flag = (yd > q_grp[i]) ? 1 : 0;
                } else if (meth == 1) {
                    sc = z_eval[i] - crits[1];
                    flag = (z_eval[i] > crits[1]) ? 1 : 0;
                } else if (meth == 2) {
                    double zc = z_eval[i] - s_med_all;
                    sc = zc - crits[2];
                    flag = (zc > crits[2]) ? 1 : 0;
                } else {
                    double zc = z_eval[i] - s_med_b[bi];
                    sc = zc - crits[3];
                    flag = (zc > crits[3]) ? 1 : 0;
                }
                score_buf[i] = sc;
                if (dm) tp[bi] += flag;
                else fp[bi] += flag;
                if (d_idx == 0 && bi == 2) {
                    out_hflags[((size_t)id * 4 + meth) * n2 + (i - n0 - n1)] = (unsigned char)flag;
                }
            }
            double stp0 = block_sum((double)tp[0], red);
            double stp1 = block_sum((double)tp[1], red);
            double stp2 = block_sum((double)tp[2], red);
            double sfp0 = block_sum((double)fp[0], red);
            double sfp1 = block_sum((double)fp[1], red);
            double sfp2 = block_sum((double)fp[2], red);

            if (d_idx == 0) {
                if (t == 0) {
                    size_t nidx = ((size_t)id * 4 + meth) * 3;
                    out_null_hits[nidx + 0] = (int)sfp0;
                    out_null_hits[nidx + 1] = (int)sfp1;
                    out_null_hits[nidx + 2] = (int)sfp2;
                }
            } else {
                double stp_arr[3] = {stp0, stp1, stp2};
                double sfp_arr[3] = {sfp0, sfp1, sfp2};
                for (int bi = 0; bi < 3; ++bi) {
                    int k_b = kb[bi];
                    int k_c = b_len[bi] - k_b;
                    double auc = ranksum_auroc(score_buf, mask, b_base[bi], b_len[bi], k_b, buf, s_mask, red);
                    if (t == 0) {
                        double tpr = (k_b > 0) ? (stp_arr[bi] / (double)k_b) : 0.0;
                        double fpr = (k_c > 0) ? (sfp_arr[bi] / (double)k_c) : 0.0;
                        size_t oidx = ((((size_t)id * 4 + (d_idx - 1)) * 4 + meth) * 3 + bi) * 3;
                        out_drift_stats[oidx + 0] = tpr;
                        out_drift_stats[oidx + 1] = fpr;
                        out_drift_stats[oidx + 2] = auc;
                    }
                }
            }
            __syncthreads();
        }
    }
}

// V1: P0 only (ranksum AUROC, natural register count)
extern "C" __global__ void study34_v1(
    const double *params, const int *bucket, const int *k_drift,
    double *work, int *work_mask, int *out_null_hits, unsigned char *out_hflags,
    double *out_drift_stats, double *out_block_feat, int *out_clip,
    int n0, int n1, int n2, int scene, int arm, int g, int start, unsigned int seed, double v0
) {
    __shared__ double buf[4096];
    __shared__ int s_mask[1024];
    __shared__ double red[BLOCK_SIZE];
    __shared__ double bg[7], phi[7], width[7], offset;
    __shared__ int event[7];
    __shared__ double crits[4];
    __shared__ double s_med_all, s_med_b[3];
    __shared__ double s_cut[3];
    study34_monolithic_body(
        params, bucket, k_drift, work, work_mask, out_null_hits, out_hflags,
        out_drift_stats, out_block_feat, out_clip,
        n0, n1, n2, scene, arm, g, start, seed, v0,
        buf, s_mask, red, bg, phi, width, offset, event, crits, s_med_all, s_med_b, s_cut
    );
}

// V2: P0 + P1 (__launch_bounds__(256, 2) enforces <= 128 regs/thread)
extern "C" __global__ __launch_bounds__(256, 2) void study34_v2(
    const double *params, const int *bucket, const int *k_drift,
    double *work, int *work_mask, int *out_null_hits, unsigned char *out_hflags,
    double *out_drift_stats, double *out_block_feat, int *out_clip,
    int n0, int n1, int n2, int scene, int arm, int g, int start, unsigned int seed, double v0
) {
    __shared__ double buf[4096];
    __shared__ int s_mask[1024];
    __shared__ double red[BLOCK_SIZE];
    __shared__ double bg[7], phi[7], width[7], offset;
    __shared__ int event[7];
    __shared__ double crits[4];
    __shared__ double s_med_all, s_med_b[3];
    __shared__ double s_cut[3];
    study34_monolithic_body(
        params, bucket, k_drift, work, work_mask, out_null_hits, out_hflags,
        out_drift_stats, out_block_feat, out_clip,
        n0, n1, n2, scene, arm, g, start, seed, v0,
        buf, s_mask, red, bg, phi, width, offset, event, crits, s_med_all, s_med_b, s_cut
    );
}

// -----------------------------------------------------------------------------
// V3: 3-kernel GPU-resident split pipeline (P0 + P1 + P2)
// -----------------------------------------------------------------------------
extern "C" __global__ void k1_generate(
    const double *params, const int *bucket, double *work, int *out_clip,
    int n0, int n1, int n2, int scene, int arm, int g, int start, unsigned int seed, double v0
) {
    __shared__ double red[BLOCK_SIZE];
    __shared__ double bg[7], phi[7], width[7], offset;
    __shared__ int event[7];

    int t = threadIdx.x;
    int id = blockIdx.x;
    int blk = id % 48;
    int r = id / 48;
    int n = n0 + n1 + n2;

    const double *xp = params + (size_t)r * (5 * n + 2);
    const double *mu = xp + n;
    const double *v = mu + n;
    const double *h = v + n;
    const double *theta = h + n;

    double *wp = work + (size_t)id * (24 * n);
    double *y = wp;
    double *ev = y + 6 * n;
    double *u_key = ev + n + 15 * n; // exact same offset as monolithic!

    unsigned int k0 = seed ^ ((unsigned int)g * 2654435761u) ^ 0x511C0000u;
    unsigned int k1 = ((unsigned int)(r + start) * 2246822519u) ^ ((unsigned int)blk * 3266489917u) ^ 0xB031C001u;

    if (t == 0) {
        unsigned int a, c, d, f;
        philox4x32_10(0u, 0u, 0u, 0u, k0, k1, a, c, d, f);
        offset = sqrt(0.1 * v0) * std_normal_single(a, c);
        for (int j = 0; j < 7; ++j) {
            philox4x32_10((unsigned int)(j + 1), 1u, 0u, 0u, k0, k1, a, c, d, f);
            bg[j] = std_normal_single(a, c);
            phi[j] = u01_open(f);
            width[j] = (scene == 5) ? 1.0 : draw_beta_15_25((unsigned int)(j + 1), 3u, 0u, 0u, k0, k1);
            if (arm == 0) event[j] = 0;
            else if (arm == 1) event[j] = (j == 6);
            else event[j] = (u01_open(d) < ((scene == 5) ? 0.02 : 0.08)) ? 1 : 0;
        }
    }
    __syncthreads();

    int clipped = 0;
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
            int hit = event[j] && (circ_dist(theta[i], phi[j]) <= 0.5 * width[j]);
            double z = ((double)hit - p_marg) * inv_sd_p;
            double val = mu[i] + offset + sc_c * (sqrt02 * bg[j] + sqrt08 * z)
                       + sc_e * std_normal_single(a, c);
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
}

extern "C" __global__ __launch_bounds__(256, 2) void k2_calibrate(
    const double *params, const int *bucket, double *work, double *dev_crits,
    int n0, int n1, int n2
) {
    __shared__ double buf[4096];
    __shared__ double red[BLOCK_SIZE];

    int t = threadIdx.x;
    int id = blockIdx.x;
    int r = id / 48;
    int n = n0 + n1 + n2;
    int sort_n = (6 * n <= 2048) ? 2048 : 4096;
    int b_base[3] = {0, n0, n0 + n1};
    int b_len[3] = {n0, n1, n2};

    const double *x = params + (size_t)r * (5 * n + 2);
    double mx = x[5 * n];
    double sxx = x[5 * n + 1];

    double *wp = work + (size_t)id * (24 * n);
    double *y = wp;
    double *ev = y + 6 * n;
    double *u = ev + n;
    double *var = u + n;
    double *vv = var + n;
    double *m_tmp = vv + n;
    double *sd_tmp = m_tmp + n;
    double *raw_z = sd_tmp + n;
    double *q_grp = raw_z + 6 * n;
    double *m_smy = q_grp + n;
    double *sd_smy = m_smy + n;

    int rank = (int)ceil(0.95 * (double)(6 * n + 1)) - 1;
    double *c_out = dev_crits + id * 4;

    for (int j = 0; j < 6; ++j) {
        fit_eb_pass(y, x, bucket, n, n0, n1, n2, j, 1, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
        for (int i = t; i < n; i += BLOCK_SIZE) buf[j * n + i] = (y[6 * i + j] - m_tmp[i]) / sd_tmp[i];
        __syncthreads();
    }
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    double c0 = buf[rank];
    if (t == 0) c_out[0] = c0;
    __syncthreads();
    fit_eb_pass(y, x, bucket, n, n0, n1, n2, -1, 1, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
    for (int i = t; i < n; i += BLOCK_SIZE) q_grp[i] = m_tmp[i] + c0 * sd_tmp[i];
    __syncthreads();

    for (int j = 0; j < 6; ++j) {
        fit_eb_pass(y, x, bucket, n, n0, n1, n2, j, 4, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
        for (int i = t; i < n; i += BLOCK_SIZE) raw_z[j * n + i] = (y[6 * i + j] - m_tmp[i]) / sd_tmp[i];
        __syncthreads();
    }
    fit_eb_pass(y, x, bucket, n, n0, n1, n2, -1, 4, mx, sxx, u, var, vv, m_smy, sd_smy, red);

    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = raw_z[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) c_out[1] = buf[rank];
    __syncthreads();

    for (int j = 0; j < 6; ++j) {
        double mj = block_median_buf(buf, raw_z + j * n, n);
        for (int i = t; i < n; i += BLOCK_SIZE) y[j * n + i] = raw_z[j * n + i] - mj;
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) c_out[2] = buf[rank];
    __syncthreads();

    for (int j = 0; j < 6; ++j) {
        double mb0 = block_median_buf(buf, raw_z + j * n + b_base[0], b_len[0]);
        double mb1 = block_median_buf(buf, raw_z + j * n + b_base[1], b_len[1]);
        double mb2 = block_median_buf(buf, raw_z + j * n + b_base[2], b_len[2]);
        for (int i = t; i < n; i += BLOCK_SIZE) {
            int bi = bucket[i];
            double mb = (bi == 0) ? mb0 : ((bi == 1) ? mb1 : mb2);
            y[j * n + i] = raw_z[j * n + i] - mb;
        }
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) c_out[3] = buf[rank];
}

extern "C" __global__ void k3_evaluate(
    const int *bucket, const int *k_drift, double *work, int *work_mask,
    const double *dev_crits, int *out_null_hits, unsigned char *out_hflags,
    double *out_drift_stats, double *out_block_feat, int n0, int n1, int n2
) {
    __shared__ double buf[1024];
    __shared__ int s_mask[1024];
    __shared__ double red[BLOCK_SIZE];
    __shared__ double crits[4];
    __shared__ double s_med_all, s_med_b[3];
    __shared__ double s_cut[3];

    int t = threadIdx.x;
    int id = blockIdx.x;
    int n = n0 + n1 + n2;
    int b_base[3] = {0, n0, n0 + n1};
    int b_len[3] = {n0, n1, n2};

    if (t < 4) crits[t] = dev_crits[id * 4 + t];
    __syncthreads();

    double *wp = work + (size_t)id * (24 * n);
    double *ev = wp + 6 * n;
    double *q_grp = wp + 18 * n;
    double *m_smy = wp + 19 * n;
    double *sd_smy = wp + 20 * n;
    double *z_eval = wp + 21 * n;
    double *u_key = wp + 22 * n;
    double *score_buf = wp + 23 * n;
    int *mask = work_mask + (size_t)id * n;

    for (int d_idx = 0; d_idx < 5; ++d_idx) {
        int kb[3] = {
            k_drift[d_idx * 3 + 0],
            k_drift[d_idx * 3 + 1],
            k_drift[d_idx * 3 + 2],
        };
        for (int bi = 0; bi < 3; ++bi) {
            int len = b_len[bi];
            int base = b_base[bi];
            int k_sel = kb[bi];
            if (k_sel <= 0) {
                if (t == 0) s_cut[bi] = -1.0;
                __syncthreads();
            } else {
                int p2 = 1;
                while (p2 < len) p2 <<= 1;
                for (int i = t; i < len; i += BLOCK_SIZE) buf[i] = u_key[base + i];
                for (int i = t + len; i < p2; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
                __syncthreads();
                bitonic_sort(buf, p2);
                if (t == 0) s_cut[bi] = buf[k_sel - 1];
                __syncthreads();
            }
        }
        for (int i = t; i < n; i += BLOCK_SIZE) {
            int bi = bucket[i];
            int dm = (kb[bi] > 0 && u_key[i] <= s_cut[bi]) ? 1 : 0;
            mask[i] = dm;
            double yd = dm ? fmin(ev[i] + 0.40, LOG_U) : ev[i];
            z_eval[i] = (yd - m_smy[i]) / sd_smy[i];
        }
        __syncthreads();

        double m_all = block_median_buf(buf, z_eval, n);
        double m_b0 = block_median_buf(buf, z_eval + b_base[0], b_len[0]);
        double m_b1 = block_median_buf(buf, z_eval + b_base[1], b_len[1]);
        double m_b2 = block_median_buf(buf, z_eval + b_base[2], b_len[2]);
        if (t == 0) {
            s_med_all = m_all;
            s_med_b[0] = m_b0;
            s_med_b[1] = m_b1;
            s_med_b[2] = m_b2;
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
            int foff = (id * 5 + d_idx) * 6;
            out_block_feat[foff + 0] = s_med_all;
            out_block_feat[foff + 1] = s_med_b[0];
            out_block_feat[foff + 2] = s_med_b[2];
            out_block_feat[foff + 3] = st0 / (double)n0;
            out_block_feat[foff + 4] = st2 / (double)n2;
            out_block_feat[foff + 5] = s_med_b[2] - s_med_b[0];
        }
        __syncthreads();

        for (int meth = 0; meth < 4; ++meth) {
            int tp[3] = {0, 0, 0};
            int fp[3] = {0, 0, 0};
            for (int i = t; i < n; i += BLOCK_SIZE) {
                int bi = bucket[i];
                int dm = mask[i];
                double yd = dm ? fmin(ev[i] + 0.40, LOG_U) : ev[i];
                double sc;
                int flag;
                if (meth == 0) {
                    sc = yd - q_grp[i];
                    flag = (yd > q_grp[i]) ? 1 : 0;
                } else if (meth == 1) {
                    sc = z_eval[i] - crits[1];
                    flag = (z_eval[i] > crits[1]) ? 1 : 0;
                } else if (meth == 2) {
                    double zc = z_eval[i] - s_med_all;
                    sc = zc - crits[2];
                    flag = (zc > crits[2]) ? 1 : 0;
                } else {
                    double zc = z_eval[i] - s_med_b[bi];
                    sc = zc - crits[3];
                    flag = (zc > crits[3]) ? 1 : 0;
                }
                score_buf[i] = sc;
                if (dm) tp[bi] += flag;
                else fp[bi] += flag;
                if (d_idx == 0 && bi == 2) {
                    out_hflags[((size_t)id * 4 + meth) * n2 + (i - n0 - n1)] = (unsigned char)flag;
                }
            }
            double stp0 = block_sum((double)tp[0], red);
            double stp1 = block_sum((double)tp[1], red);
            double stp2 = block_sum((double)tp[2], red);
            double sfp0 = block_sum((double)fp[0], red);
            double sfp1 = block_sum((double)fp[1], red);
            double sfp2 = block_sum((double)fp[2], red);

            if (d_idx == 0) {
                if (t == 0) {
                    size_t nidx = ((size_t)id * 4 + meth) * 3;
                    out_null_hits[nidx + 0] = (int)sfp0;
                    out_null_hits[nidx + 1] = (int)sfp1;
                    out_null_hits[nidx + 2] = (int)sfp2;
                }
            } else {
                double stp_arr[3] = {stp0, stp1, stp2};
                double sfp_arr[3] = {sfp0, sfp1, sfp2};
                for (int bi = 0; bi < 3; ++bi) {
                    int k_b = kb[bi];
                    int k_c = b_len[bi] - k_b;
                    double auc = ranksum_auroc(score_buf, mask, b_base[bi], b_len[bi], k_b, buf, s_mask, red);
                    if (t == 0) {
                        double tpr = (k_b > 0) ? (stp_arr[bi] / (double)k_b) : 0.0;
                        double fpr = (k_c > 0) ? (sfp_arr[bi] / (double)k_c) : 0.0;
                        size_t oidx = ((((size_t)id * 4 + (d_idx - 1)) * 4 + meth) * 3 + bi) * 3;
                        out_drift_stats[oidx + 0] = tpr;
                        out_drift_stats[oidx + 1] = fpr;
                        out_drift_stats[oidx + 2] = auc;
                    }
                }
            }
            __syncthreads();
        }
    }
}
