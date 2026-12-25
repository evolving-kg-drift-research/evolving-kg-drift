// P3.5a CUDA C++ FP64 kernels: Multi-feature single-pair shock-vs-drift identifiability.
// Appended read-only to M2-P3C/kernels.cu + M2-P33/p33.cu + M2-P34A/p34a.cu + M2-P34B/p34b.cu.
// Strictly preserves FP64 flags, Philox4x32-10, and zero-leakage centering.

#define P35A_NFEAT 18

__device__ void compute_18_features(
    const double *z_eval,
    const double *sd_smy,
    const int *bucket,
    int n0, int n1, int n2,
    double *buf,
    double *red,
    double *out
) {
    int t = threadIdx.x;
    int n = n0 + n1 + n2;
    int b_base[3] = {0, n0, n0 + n1};
    int b_len[3] = {n0, n1, n2};

    // 1. Sort all z_eval once -> Q25, Q50, Q75, Q90, Q95
    int p2 = 1;
    while (p2 < n) p2 <<= 1;
    for (int i = t; i < n; i += BLOCK_SIZE) buf[i] = z_eval[i];
    for (int i = t + n; i < p2; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, p2);
    double q25 = sorted_q_lin(buf, n, 0.25);
    double q50 = sorted_q_lin(buf, n, 0.50);
    double q75 = sorted_q_lin(buf, n, 0.75);
    double q90 = sorted_q_lin(buf, n, 0.90);
    double q95 = sorted_q_lin(buf, n, 0.95);
    __syncthreads();

    // 2. Bucket medians (reuse block_median_buf from p33.cu)
    double mb0 = block_median_buf(buf, z_eval + b_base[0], b_len[0]);
    double mb1 = block_median_buf(buf, z_eval + b_base[1], b_len[1]);
    double mb2 = block_median_buf(buf, z_eval + b_base[2], b_len[2]);

    // 3. Means and bucket tails (> 2.0)
    double loc_z = 0.0;
    double loc_ls = 0.0;
    int tl0 = 0, tl1 = 0, tl2 = 0;
    for (int i = t; i < n; i += BLOCK_SIZE) {
        double zi = z_eval[i];
        loc_z += zi;
        loc_ls += log(sd_smy[i]);
        if (zi > 2.0) {
            int bi = bucket[i];
            if (bi == 0) ++tl0;
            else if (bi == 1) ++tl1;
            else ++tl2;
        }
    }
    double sum_z = block_sum(loc_z, red);
    double sum_ls = block_sum(loc_ls, red);
    double st0 = block_sum((double)tl0, red);
    double st1 = block_sum((double)tl1, red);
    double st2 = block_sum((double)tl2, red);
    double mean_z = sum_z / (double)n;
    double mean_ls = sum_ls / (double)n;

    // 4. Central moments & Pearson corr(z_eval, log(sd_smy))
    double loc_zz = 0.0;
    double loc_ll = 0.0;
    double loc_zl = 0.0;
    double loc_z4 = 0.0;
    for (int i = t; i < n; i += BLOCK_SIZE) {
        double dz = z_eval[i] - mean_z;
        double dl = log(sd_smy[i]) - mean_ls;
        double dz2 = dz * dz;
        loc_zz += dz2;
        loc_ll += dl * dl;
        loc_zl += dz * dl;
        loc_z4 += dz2 * dz2;
    }
    double sum_zz = block_sum(loc_zz, red);
    double sum_ll = block_sum(loc_ll, red);
    double sum_zl = block_sum(loc_zl, red);
    double sum_z4 = block_sum(loc_z4, red);

    if (t == 0) {
        double iqr = q75 - q25;
        double skew_b = (iqr > 1e-12) ? ((q75 + q25 - 2.0 * q50) / iqr) : 0.0;
        double var_z = fmax(sum_zz / (double)n, 0.0);
        double sd_z = sqrt(var_z);
        double kurt_ex = (sd_z > 1e-12) ? ((sum_z4 / (double)n) / (var_z * var_z) - 3.0) : 0.0;
        double denom_c = sqrt(fmax(sum_zz * sum_ll, 0.0));
        double corr_zl = (denom_c > 1e-12) ? (sum_zl / denom_c) : 0.0;

        out[0] = q50;
        out[1] = q25;
        out[2] = q75;
        out[3] = mb0;
        out[4] = mb1;
        out[5] = mb2;
        out[6] = st0 / (double)n0;
        out[7] = st1 / (double)n1;
        out[8] = st2 / (double)n2;
        out[9] = iqr;
        out[10] = skew_b;
        out[11] = sd_z;
        out[12] = mean_z;
        out[13] = q90;
        out[14] = q95;
        out[15] = kurt_ex;
        out[16] = mb2 - mb0;
        out[17] = corr_zl;
    }
    __syncthreads();
}

// -----------------------------------------------------------------------------
// Kernel 1: Generate data, fit EB_smyth + EB_adaptive LOO-6 crits,
// pre-sort drift selection cutoffs, extract 18 features for 0% null,
// and record EB_smyth / EB_adaptive calibration hits & hub flags.
// scene: 0=none, 3=local, 4=interaction, 5=global
// arm:   0=C0E0(none), 1=C0E1(forced eval shock), 2=natural
// -----------------------------------------------------------------------------
extern "C" __global__ __launch_bounds__(256, 2) void p35a_gen_cal(
    const double *params,        // [batch, 5*n + 2]
    const int *bucket,           // [n]
    const int *k_table,          // [9, 3]
    double *work,                // [batch*48, 26*n]
    double *dev_cuts,            // [batch*48, 3, 9]
    int *out_null_hits,          // [batch*48, 2, 3] (EB_smyth, EB_adaptive)
    unsigned char *out_hflags,   // [batch*48, 2, n2]
    double *out_null_feats,      // [batch*48, 18]
    int *out_clip,               // [batch*48]
    int n0, int n1, int n2,
    int scene, int arm, int g, int start, unsigned int seed, double v0
) {
    __shared__ double buf[4096];
    __shared__ double red[BLOCK_SIZE];
    __shared__ double bg[7], phi[7], width[7], offset;
    __shared__ int event[7];
    __shared__ double crits[2];
    __shared__ double s_cadapt;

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
    double *q_grp = raw_z + 6 * n;   // [n]   (18n, unused)
    double *m_smy = q_grp + n;       // [n]   (19n)
    double *sd_smy = m_smy + n;      // [n]   (20n)
    double *z_eval = sd_smy + n;     // [n]   (21n)
    double *u_key = z_eval + n;      // [n]   (22n)

    unsigned int k0 = seed ^ ((unsigned int)g * 2654435761u) ^ 0x511C0000u;
    unsigned int k1 = ((unsigned int)(r + start) * 2246822519u) ^ ((unsigned int)blk * 3266489917u) ^ 0xB035A001u;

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

    // Fit EB_smyth (mode=4) LOO-6 z_ij -> raw_z[6*n]
    for (int j = 0; j < 6; ++j) {
        fit_eb_pass(y, x, bucket, n, n0, n1, n2, j, 4, mx, sxx, u, var, vv, m_tmp, sd_tmp, red);
        for (int i = t; i < n; i += BLOCK_SIZE) raw_z[j * n + i] = (y[6 * i + j] - m_tmp[i]) / sd_tmp[i];
        __syncthreads();
    }
    fit_eb_pass(y, x, bucket, n, n0, n1, n2, -1, 4, mx, sxx, u, var, vv, m_smy, sd_smy, red);

    // crits[0]: EB_smyth
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = raw_z[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[0] = buf[rank];
    __syncthreads();

    // crits[1]: EB_adaptive = min(Q50, Q25 + Z75)
    for (int j = 0; j < 6; ++j) {
        double q25, q50;
        block_q25_q50_buf(buf, raw_z + j * n, n, q25, q50);
        double cad = fmin(q50, q25 + Z75);
        for (int i = t; i < n; i += BLOCK_SIZE) y[j * n + i] = raw_z[j * n + i] - cad;
        __syncthreads();
    }
    for (int i = t; i < 6 * n; i += BLOCK_SIZE) buf[i] = y[i];
    for (int i = 6 * n + t; i < sort_n; i += BLOCK_SIZE) buf[i] = DBL_MAX_VAL;
    __syncthreads();
    bitonic_sort(buf, sort_n);
    if (t == 0) crits[1] = buf[rank];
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

    // Evaluate 0% null z_eval
    for (int i = t; i < n; i += BLOCK_SIZE) {
        z_eval[i] = (ev[i] - m_smy[i]) / sd_smy[i];
    }
    __syncthreads();

    // Extract 18 features
    compute_18_features(z_eval, sd_smy, bucket, n0, n1, n2, buf, red, out_null_feats + (size_t)id * P35A_NFEAT);

    // Calibration reference: EB_smyth (0) and EB_adaptive (1)
    double q25_e, q50_e;
    block_q25_q50_buf(buf, z_eval, n, q25_e, q50_e);
    if (t == 0) s_cadapt = fmin(q50_e, q25_e + Z75);
    __syncthreads();

    for (int meth = 0; meth < 2; ++meth) {
        int fp[3] = {0, 0, 0};
        for (int i = t; i < n; i += BLOCK_SIZE) {
            int bi = bucket[i];
            int flag = (meth == 0) ? ((z_eval[i] > crits[0]) ? 1 : 0) : (((z_eval[i] - s_cadapt) > crits[1]) ? 1 : 0);
            fp[bi] += flag;
            if (bi == 2) {
                out_hflags[((size_t)id * 2 + meth) * n2 + (i - n0 - n1)] = (unsigned char)flag;
            }
        }
        double sfp0 = block_sum((double)fp[0], red);
        double sfp1 = block_sum((double)fp[1], red);
        double sfp2 = block_sum((double)fp[2], red);
        if (t == 0) {
            size_t oidx = ((size_t)id * 2 + meth) * 3;
            out_null_hits[oidx + 0] = (int)sfp0;
            out_null_hits[oidx + 1] = (int)sfp1;
            out_null_hits[oidx + 2] = (int)sfp2;
        }
    }
}

// -----------------------------------------------------------------------------
// Kernel 2: Extract 18 features for all 27 drift configs (9 fracs x 3 pats)
// for a single amplitude `dose`. No AUROC loops -> very fast and low registers.
// -----------------------------------------------------------------------------
extern "C" __global__ __launch_bounds__(256, 2) void p35a_eval_amp_feats(
    const int *bucket,          // [n]
    const int *k_table,         // [9, 3]
    const double *work,         // [batch*48, 26*n]
    double *z_buf_global,       // [batch*48, n]
    const double *dev_cuts,     // [batch*48, 3, 9]
    double *out_feats,          // [batch*48, 27, 18]
    int n0, int n1, int n2, double dose
) {
    __shared__ double buf[1024];
    __shared__ double red[BLOCK_SIZE];

    int t = threadIdx.x;
    int id = blockIdx.x;
    int n = n0 + n1 + n2;

    const double *wp = work + (size_t)id * (26 * n);
    const double *ev = wp + 6 * n;
    const double *m_smy = wp + 19 * n;
    const double *sd_smy = wp + 20 * n;
    const double *u_key = wp + 22 * n;
    double *z_eval = z_buf_global + (size_t)id * n;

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
                double yd = dm ? fmin(ev[i] + dose, LOG_U) : ev[i];
                z_eval[i] = (yd - m_smy[i]) / sd_smy[i];
            }
            __syncthreads();
            compute_18_features(
                z_eval, sd_smy, bucket, n0, n1, n2, buf, red,
                out_feats + ((size_t)id * 27 + cfg) * P35A_NFEAT
            );
        }
    }
}
