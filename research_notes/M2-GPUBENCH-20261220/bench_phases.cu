// Isolated phase-breakdown diagnostic kernel for P3.3 RTX 2050 benchmark.
// Appended to M2-P3C-20261220/kernels.cu + M2-P33-20261220/p33.cu (read-only).
// stop_phase: 1=data_gen, 2=eb_calibration, 3=drift_eval_no_auc, 4=full_with_auc

extern "C" __global__ void study33_phased(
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
    int stop_phase
) {
    __shared__ double buf[4096];
    __shared__ double red[BLOCK_SIZE];
    __shared__ double bg[7], phi[7], width[7], offset;
    __shared__ int event[7];
    __shared__ double crits[4];
    __shared__ double s_med_all, s_med_b[3];
    __shared__ double s_cut[3];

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
    if (stop_phase == 1) return;

    int rank = (int)ceil(0.95 * (double)(6 * n + 1)) - 1;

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
    if (stop_phase == 2) return;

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
                    double auc = (stop_phase == 4)
                        ? compute_auroc_loc_par(score_buf, mask, b_base[bi], b_len[bi], k_b, red)
                        : 0.0;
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
