// Native CUDA C++ FP64 kernels for P3.0c & P3.1c (RTX 2050 compute_86).
// Compiled strictly with: --fmad=false --prec-div=true --prec-sqrt=true --ftz=false

#define BLOCK_SIZE 256
#define MAX_N 600
#define DBL_MAX_VAL 1.7976931348623157e308
#define TWO_PI 6.28318530717958647692
#define INV_2P32 2.3283064365386962890625e-10
#define Z95 1.6448536269514722
#define LOG_L -13.815510557964274
#define LOG_U 0.6931476805598204

// -----------------------------------------------------------------------------
// Exact counter-based Philox4x32-10 PRNG (matches NumPy reference bit-for-bit)
// -----------------------------------------------------------------------------
__device__ __forceinline__ void philox_round(
    unsigned int &c0, unsigned int &c1, unsigned int &c2, unsigned int &c3,
    unsigned int k0, unsigned int k1
) {
    unsigned int lo0 = c0 * 0xD2511F53u;
    unsigned int hi0 = __umulhi(c0, 0xD2511F53u);
    unsigned int lo1 = c2 * 0xCD9E8D57u;
    unsigned int hi1 = __umulhi(c2, 0xCD9E8D57u);
    c0 = hi1 ^ c1 ^ k0;
    c1 = lo1;
    c2 = hi0 ^ c3 ^ k1;
    c3 = lo0;
}

__device__ __forceinline__ void philox4x32_10(
    unsigned int c0, unsigned int c1, unsigned int c2, unsigned int c3,
    unsigned int k0, unsigned int k1,
    unsigned int &o0, unsigned int &o1, unsigned int &o2, unsigned int &o3
) {
    o0 = c0; o1 = c1; o2 = c2; o3 = c3;
    #pragma unroll
    for (int r = 0; r < 10; ++r) {
        philox_round(o0, o1, o2, o3, k0, k1);
        k0 += 0x9E3779B9u;
        k1 += 0xBB67AE85u;
    }
}

__device__ __forceinline__ double u01_open(unsigned int x) {
    return ((double)x + 0.5) * INV_2P32;
}

__device__ __forceinline__ void box_muller(
    unsigned int x0, unsigned int x1, double &z0, double &z1
) {
    double r = sqrt(-2.0 * log(u01_open(x0)));
    double ang = TWO_PI * u01_open(x1);
    z0 = r * cos(ang);
    z1 = r * sin(ang);
}

__device__ __forceinline__ double std_normal_single(unsigned int x0, unsigned int x1) {
    return sqrt(-2.0 * log(u01_open(x0))) * cos(TWO_PI * u01_open(x1));
}

__device__ __forceinline__ double circ_dist(double a, double b) {
    double d = fabs(a - b);
    return (d > 0.5) ? (1.0 - d) : d;
}

// Branchless exact Beta(1.5, 2.5) = G1/(G1+G2) using Gamma(0.5)=0.5*Z^2 and Gamma(1)=Exp(1)
__device__ __forceinline__ double draw_beta_15_25(
    unsigned int c0, unsigned int c1, unsigned int c2, unsigned int c3,
    unsigned int k0, unsigned int k1
) {
    unsigned int a0, a1, a2, a3, b0, b1, b2, b3;
    philox4x32_10(c0, c1, c2, c3, k0, k1, a0, a1, a2, a3);
    philox4x32_10(c0, c1, c2 + 1u, c3, k0, k1, b0, b1, b2, b3);
    double z1 = std_normal_single(a0, a1);
    double z2 = std_normal_single(a2, a3);
    double e1 = -log(u01_open(b0));
    double e2 = -log(u01_open(b1));
    double e3 = -log(u01_open(b2));
    double g1 = 0.5 * z1 * z1 + e1;
    double g2 = 0.5 * z2 * z2 + e2 + e3;
    return g1 / (g1 + g2);
}

// -----------------------------------------------------------------------------
// Special functions for Smyth (2004) EB (ported from step3/methods.py, FP64)
// -----------------------------------------------------------------------------
__device__ double digamma_d(double x) {
    double out = 0.0;
    double cur = x;
    while (cur < 8.0) {
        out -= 1.0 / cur;
        cur += 1.0;
    }
    double inv = 1.0 / cur;
    double inv2 = inv * inv;
    out += log(cur) - 0.5 * inv
        - inv2 * (1.0 / 12.0 - inv2 * (1.0 / 120.0 - inv2 * (1.0 / 252.0 - inv2 * (1.0 / 240.0))));
    return out;
}

__device__ double trigamma_d(double x) {
    double out = 0.0;
    double cur = x;
    while (cur < 8.0) {
        out += 1.0 / (cur * cur);
        cur += 1.0;
    }
    double inv = 1.0 / cur;
    double inv2 = inv * inv;
    out += inv + 0.5 * inv2
        + inv2 * inv * (1.0 / 6.0 - inv2 * (1.0 / 30.0 - inv2 * (1.0 / 42.0 - inv2 * (1.0 / 30.0))));
    return out;
}

// Solve trigamma(d0/2) = excess via exact 80-step geometric bisection
__device__ double solve_smyth_d0(double excess) {
    if (excess <= 1e-9) return 1e30; // infinity sentinel
    double lo_y = 1e-3;
    double hi_y = 1e6;
    if (trigamma_d(hi_y) >= excess) return 1e30;
    if (trigamma_d(lo_y) <= excess) return 2.0 * lo_y;
    for (int it = 0; it < 80; ++it) {
        double mid = sqrt(lo_y * hi_y);
        if (trigamma_d(mid) > excess) lo_y = mid;
        else hi_y = mid;
    }
    return 2.0 * sqrt(lo_y * hi_y);
}

// -----------------------------------------------------------------------------
// Shared-memory parallel reductions & bitonic sort (256 threads/block)
// -----------------------------------------------------------------------------
__device__ __forceinline__ double block_sum(double val, double *s_red) {
    int tid = threadIdx.x;
    s_red[tid] = val;
    __syncthreads();
    for (int s = BLOCK_SIZE >> 1; s > 0; s >>= 1) {
        if (tid < s) s_red[tid] += s_red[tid + s];
        __syncthreads();
    }
    double res = s_red[0];
    __syncthreads();
    return res;
}

__device__ void bitonic_sort(double *arr, int sort_len) {
    int tid = threadIdx.x;
    for (int k = 2; k <= sort_len; k <<= 1) {
        for (int j = k >> 1; j > 0; j >>= 1) {
            for (int i = tid; i < sort_len; i += BLOCK_SIZE) {
                int ixj = i ^ j;
                if (ixj > i) {
                    bool asc = ((i & k) == 0);
                    double vi = arr[i];
                    double vj = arr[ixj];
                    if ((asc && vi > vj) || (!asc && vi < vj)) {
                        arr[i] = vj;
                        arr[ixj] = vi;
                    }
                }
            }
            __syncthreads();
        }
    }
}

// Helper: fit one EB pass on `y` with `k_use` calibration columns (skipping `skip_j` if >= 0)
// Writes per-entity `pred_m[i]` and `pred_sd[i]`.
// mode: 0=EB_orig(pooled all), 1=EB_group(pooled bucket), 2=shrink10, 3=shrink5, 4=smyth
__device__ void fit_eb_pass(
    const double *y_cal, const double *x_logd, const int *bucket,
    int n_ent, int n0, int n1, int n2, int skip_j, int mode,
    double mean_x, double sxx,
    double *u_arr, double *s2_arr, double *v_arr, double *pred_m, double *pred_sd,
    double *s_red
) {
    int tid = threadIdx.x;
    int k = (skip_j < 0) ? 6 : 5;
    double inv_k = 1.0 / (double)k;
    double inv_km1 = 1.0 / (double)(k - 1);

    // 1. Entity means and sample variances
    double loc_sum_y = 0.0;
    double loc_sum_xy = 0.0;
    double loc_b0 = 0.0, loc_b1 = 0.0, loc_b2 = 0.0;
    for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
        double sy = 0.0;
        const double *row = y_cal + i * 6;
        for (int j = 0; j < 6; ++j) {
            if (j == skip_j) continue;
            sy += row[j];
        }
        double mu = sy * inv_k;
        double ss = 0.0;
        for (int j = 0; j < 6; ++j) {
            if (j == skip_j) continue;
            double d = row[j] - mu;
            ss += d * d;
        }
        double sv = ss * inv_km1;
        u_arr[i] = mu;
        s2_arr[i] = sv;
        loc_sum_y += mu;
        loc_sum_xy += (x_logd[i] - mean_x) * mu;
        int bi = bucket[i];
        if (bi == 0) loc_b0 += sv;
        else if (bi == 1) loc_b1 += sv;
        else loc_b2 += sv;
    }

    double sum_y = block_sum(loc_sum_y, s_red);
    double sum_xy = block_sum(loc_sum_xy, s_red);
    double sum_s0 = block_sum(loc_b0, s_red);
    double sum_s1 = block_sum(loc_b1, s_red);
    double sum_s2 = block_sum(loc_b2, s_red);

    double mean_y = sum_y / (double)n_ent;
    double c1 = sum_xy / sxx;
    double c0 = mean_y - c1 * mean_x;

    double vg0 = sum_s0 / (double)n0;
    double vg1 = sum_s1 / (double)n1;
    double vg2 = sum_s2 / (double)n2;
    double v_all = (sum_s0 + sum_s1 + sum_s2) / (double)n_ent;

    // 2. If Smyth (mode==4), compute bucket-normalized log-variance dispersion
    double d0_smyth = 1e30;
    if (mode == 4) {
        double psi_h = digamma_d(0.5 * (double)(k - 1));
        double tri_h = trigamma_d(0.5 * (double)(k - 1));
        double log_h = log(0.5 * (double)(k - 1));
        double loc_e = 0.0;
        double loc_cnt = 0.0;
        for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
            int bi = bucket[i];
            double vg = (bi == 0) ? vg0 : ((bi == 1) ? vg1 : vg2);
            double ratio = s2_arr[i] / fmax(vg, 1e-15);
            if (isfinite(ratio) && ratio > 1e-15) {
                double e = log(ratio) - psi_h + log_h;
                loc_e += e;
                loc_cnt += 1.0;
            }
        }
        double sum_e = block_sum(loc_e, s_red);
        double cnt_e = block_sum(loc_cnt, s_red);
        if (cnt_e >= 3.0) {
            double mean_e = sum_e / cnt_e;
            double loc_ss = 0.0;
            for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
                int bi = bucket[i];
                double vg = (bi == 0) ? vg0 : ((bi == 1) ? vg1 : vg2);
                double ratio = s2_arr[i] / fmax(vg, 1e-15);
                if (isfinite(ratio) && ratio > 1e-15) {
                    double d = (log(ratio) - psi_h + log_h) - mean_e;
                    loc_ss += d * d;
                }
            }
            double ss_e = block_sum(loc_ss, s_red);
            double excess = ss_e / (cnt_e - 1.0) - tri_h;
            if (tid == 0) s_red[1] = solve_smyth_d0(excess);
            __syncthreads();
            d0_smyth = s_red[1];
            __syncthreads();
        }
    }

    // 3. Moderated variance, residuals, and tau^2
    double loc_vsum = 0.0;
    double loc_rss = 0.0;
    for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
        int bi = bucket[i];
        double vg = (bi == 0) ? vg0 : ((bi == 1) ? vg1 : vg2);
        double si = s2_arr[i];
        double vi;
        if (mode == 0) {
            vi = v_all;
        } else if (mode == 1) {
            vi = vg;
        } else if (mode == 2) {
            vi = (10.0 * vg + (double)(k - 1) * si) / (10.0 + (double)(k - 1));
        } else if (mode == 3) {
            vi = (5.0 * vg + (double)(k - 1) * si) / (5.0 + (double)(k - 1));
        } else {
            if (d0_smyth >= 1e29) vi = vg;
            else vi = (d0_smyth * vg + (double)(k - 1) * si) / (d0_smyth + (double)(k - 1));
        }
        vi = fmax(vi, 1e-12);
        v_arr[i] = vi;
        loc_vsum += vi;
        double tr = c0 + c1 * x_logd[i];
        double r = u_arr[i] - tr;
        pred_m[i] = tr; // temporary storage for trend
        loc_rss += r * r;
    }
    double v_mean = block_sum(loc_vsum, s_red) / (double)n_ent;
    double rss = block_sum(loc_rss, s_red);
    double r_var = rss / (double)(n_ent - 2);
    double tau = fmax(0.0, r_var - v_mean * inv_k);

    // 4. Final posterior mean and predictive SD
    for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
        double vi = v_arr[i];
        double w = (tau > 0.0) ? (tau / (tau + vi * inv_k)) : 0.0;
        double tr = pred_m[i];
        pred_m[i] = tr + w * (u_arr[i] - tr);
        pred_sd[i] = sqrt(vi * (1.0 + w * inv_k));
    }
    __syncthreads();
}

// -----------------------------------------------------------------------------
// Unit test kernel: verify bit-exact Philox4x32-10 + Box-Muller + Beta(1.5,2.5)
// -----------------------------------------------------------------------------
extern "C" __global__ void test_philox_kernel(
    unsigned int seed, unsigned int count,
    double *out_u, double *out_z, double *out_beta
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= (int)count) return;
    unsigned int o0, o1, o2, o3;
    philox4x32_10((unsigned int)i, 0u, 0u, 0u, seed, 0x12345678u, o0, o1, o2, o3);
    out_u[i] = u01_open(o0);
    double z0, z1;
    box_muller(o1, o2, z0, z1);
    out_z[i] = z0;
    out_beta[i] = draw_beta_15_25((unsigned int)i, 1u, 0u, 0u, seed, 0x12345678u);
}

// -----------------------------------------------------------------------------
// P3.0c kernel: 1 block = 1 (rep_offset, block_idx)
// Arms:
//   0: global_p02        4: graded_magnitude
//   1: bernoulli_cov75   5: distance_decay
//   2: community_indep   6: hetero_local
//   3: subgraph_radius   7: two_regime
// -----------------------------------------------------------------------------
extern "C" __global__ void p30c_kernel(
    const double *x_logd,     // [batch_reps, n_ent]
    const int *bucket,        // [batch_reps, n_ent]
    const double *mu_base,    // [batch_reps, n_ent]  (-3 + 0.15*log1p(d) + sqrt(tau)*u)
    const double *v_base,     // [batch_reps, n_ent]
    const double *h_arr,      // [batch_reps, n_ent]
    const double *theta_arr,  // [batch_reps, n_ent]
    const double *mean_x_arr, // [batch_reps]
    const double *sxx_arr,    // [batch_reps]
    double *work_y,           // [batch_reps * 48, n_ent * 7]
    double *work_ent,         // [batch_reps * 48, n_ent * 5]  (u, s2, v, pm, psd)
    int *out_hits,            // [batch_reps, 48, 3]
    int *out_clip,            // [batch_reps, 48]
    int *out_events,          // [batch_reps, 48, 7]  (pair shock event E_bj)
    int n_ent, int n0, int n1, int n2,
    double v0, int arm, int g, int rep_start, unsigned int seed
) {
    __shared__ double sort_buf[4096];
    __shared__ double s_red[BLOCK_SIZE];
    __shared__ double pair_ev[7];
    __shared__ double pair_phi[7];
    __shared__ double pair_q[7];
    __shared__ double pair_amp[7];
    __shared__ double pair_cbg[7];
    __shared__ double pair_e2[7];
    __shared__ double pair_comm[4 * 7];
    __shared__ double s_ab;

    int tid = threadIdx.x;
    int bid_local = blockIdx.x;
    int r_loc = bid_local / 48;
    int blk = bid_local % 48;
    int r_abs = rep_start + r_loc;
    int sort_len = (6 * n_ent <= 2048) ? 2048 : 4096;

    const double *x_r = x_logd + r_loc * n_ent;
    const int *b_r = bucket + r_loc * n_ent;
    const double *mu_r = mu_base + r_loc * n_ent;
    const double *v_r = v_base + r_loc * n_ent;
    const double *h_r = h_arr + r_loc * n_ent;
    const double *th_r = theta_arr + r_loc * n_ent;
    double mean_x = mean_x_arr[r_loc];
    double sxx = sxx_arr[r_loc];

    double *y_all = work_y + (size_t)bid_local * n_ent * 7; // [n_ent, 6] cal then [n_ent] eval
    double *y_cal = y_all;
    double *y_eval = y_all + n_ent * 6;
    double *u_arr = work_ent + (size_t)bid_local * n_ent * 5;
    double *s2_arr = u_arr + n_ent;
    double *v_arr = s2_arr + n_ent;
    double *pred_m = v_arr + n_ent;
    double *pred_sd = pred_m + n_ent;

    unsigned int key0 = seed ^ (unsigned int)(g * 2654435761u);
    unsigned int key1 = (unsigned int)(r_abs * 2246822519u) ^ (unsigned int)(blk * 3266489917u) ^ 0xA030C001u;

    // Pair-level random variables (single thread deterministic fill)
    if (tid == 0) {
        unsigned int o0, o1, o2, o3;
        philox4x32_10(0u, 0u, 0u, 0u, key0, key1, o0, o1, o2, o3);
        s_ab = sqrt(0.1 * v0) * std_normal_single(o0, o1);
        for (int j = 0; j < 7; ++j) {
            unsigned int p0, p1, p2, p3, q0, q1, q2, q3;
            philox4x32_10((unsigned int)(j + 1), 1u, 0u, 0u, key0, key1, p0, p1, p2, p3);
            philox4x32_10((unsigned int)(j + 1), 2u, 0u, 0u, key0, key1, q0, q1, q2, q3);
            pair_cbg[j] = std_normal_single(p0, p1);
            double u_ev = u01_open(p2);
            double phi = u01_open(p3);
            double amp = -log(u01_open(q0));
            double u_e2 = u01_open(q1);
            pair_phi[j] = phi;
            pair_amp[j] = amp;
            pair_e2[j] = (u_e2 < 0.12) ? 1.0 : 0.0;
            double ev = 0.0;
            if (arm == 0) ev = (u_ev < 0.02) ? 1.0 : 0.0;
            else if (arm == 1) ev = (u_ev < 0.04) ? 1.0 : 0.0;
            else if (arm == 2) ev = 0.0;
            else if (arm == 3 || arm == 5) ev = (u_ev < 0.08) ? 1.0 : 0.0;
            else if (arm == 4 || arm == 6) ev = (u_ev < 0.10) ? 1.0 : 0.0;
            else if (arm == 7) ev = (u_ev < 0.025) ? 1.0 : 0.0;
            pair_ev[j] = ev;
            pair_q[j] = (arm == 3) ? draw_beta_15_25((unsigned int)(j + 1), 3u, 0u, 0u, key0, key1) : 0.0;
            if (arm == 2) {
                unsigned int c0, c1, c2, c3;
                philox4x32_10((unsigned int)(j + 1), 4u, 0u, 0u, key0, key1, c0, c1, c2, c3);
                pair_comm[j * 4 + 0] = (u01_open(c0) < 0.04) ? 1.0 : 0.0;
                pair_comm[j * 4 + 1] = (u01_open(c1) < 0.04) ? 1.0 : 0.0;
                pair_comm[j * 4 + 2] = (u01_open(c2) < 0.04) ? 1.0 : 0.0;
                pair_comm[j * 4 + 3] = (u01_open(c3) < 0.04) ? 1.0 : 0.0;
                out_events[bid_local * 7 + j] = (int)(pair_comm[j * 4 + 0] + pair_comm[j * 4 + 1] + pair_comm[j * 4 + 2] + pair_comm[j * 4 + 3]);
            } else {
                out_events[bid_local * 7 + j] = (int)ev;
            }
        }
    }
    __syncthreads();

    // Closed-form normalization constants
    const double em_dd = 0.24 * (1.0 - exp(-0.5 / 0.12));
    const double em2_dd = 0.12 * (1.0 - exp(-1.0 / 0.12));
    const double er_dd = 0.08 * em_dd;
    const double sd_dd = sqrt(0.08 * em2_dd - er_dd * er_dd);
    const double sqrt02 = sqrt(0.2);
    const double sqrt08 = sqrt(0.8);
    const double sqrt06 = sqrt(0.6);
    const double sqrt04 = sqrt(0.4);
    const double sd_p02 = sqrt(0.02 * 0.98);
    const double sd_p03 = sqrt(0.03 * 0.97);
    const double sd_p04 = sqrt(0.04 * 0.96);
    const double sd_grad = sqrt(0.144375);
    const double sd_r1 = sqrt(0.01875 * (1.0 - 0.01875));
    const double inv_sqrt2 = 0.70710678118654752440;

    int loc_clip = 0;
    for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
        int bi = b_r[i];
        double vi = v_r[i];
        double rho = (bi == 0) ? 0.20 : ((bi == 1) ? 0.35 : 0.70);
        if (arm == 6) {
            double phi_h = 0.5 * erfc(-h_r[i] * inv_sqrt2);
            rho += 0.19 * (2.0 * phi_h - 1.0);
        }
        double sc_c = sqrt(vi * rho);
        double sc_e = sqrt(vi * (1.0 - rho));
        double base_mu = mu_r[i] + s_ab;
        double thi = th_r[i];
        int comm = i & 3;
        // Within-bucket round-robin community id matches Python (index within bucket % 4)
        if (bi == 1) comm = (i - n0) & 3;
        else if (bi == 2) comm = (i - n0 - n1) & 3;

        for (int j = 0; j < 7; ++j) {
            unsigned int o0, o1, o2, o3;
            philox4x32_10((unsigned int)i, (unsigned int)j, 10u, 0u, key0, key1, o0, o1, o2, o3);
            double e_ij = std_normal_single(o0, o1);
            double u_m1 = u01_open(o2);
            double u_m2 = u01_open(o3);
            double z_sh = 0.0;
            if (arm == 0) {
                z_sh = (pair_ev[j] - 0.02) / sd_p02;
            } else if (arm == 1) {
                double m = (u_m1 < 0.75) ? 1.0 : 0.0;
                z_sh = (pair_ev[j] * m - 0.03) / sd_p03;
            } else if (arm == 2) {
                double r = pair_comm[j * 4 + comm];
                z_sh = (r - 0.04) / sd_p04;
            } else if (arm == 3) {
                double cd = circ_dist(thi, pair_phi[j]);
                double m = (cd <= 0.5 * pair_q[j]) ? 1.0 : 0.0;
                z_sh = (pair_ev[j] * m - 0.03) / sd_p03;
            } else if (arm == 4 || arm == 6) {
                double m = (u_m1 < 0.75) ? 1.0 : 0.0;
                z_sh = (pair_ev[j] * m * pair_amp[j] - 0.075) / sd_grad;
            } else if (arm == 5) {
                double cd = circ_dist(thi, pair_phi[j]);
                double m = exp(-cd / 0.12);
                z_sh = (pair_ev[j] * m - er_dd) / sd_dd;
            } else if (arm == 7) {
                double m1 = (u_m1 < 0.75) ? 1.0 : 0.0;
                double m2 = (u_m2 < 0.25) ? 1.0 : 0.0;
                double z1 = (pair_ev[j] * m1 - 0.01875) / sd_r1;
                double z2 = (pair_e2[j] * m2 - 0.03) / sd_p03;
                z_sh = sqrt06 * z1 + sqrt04 * z2;
            }
            double y = base_mu + sc_c * (sqrt02 * pair_cbg[j] + sqrt08 * z_sh) + sc_e * e_ij;
            if (y < LOG_L) { y = LOG_L; ++loc_clip; }
            else if (y > LOG_U) { y = LOG_U; ++loc_clip; }
            if (j < 6) y_cal[i * 6 + j] = y;
            else y_eval[i] = y;
        }
    }
    double tot_clip = block_sum((double)loc_clip, s_red);
    if (tid == 0) out_clip[bid_local] = (int)tot_clip;
    __syncthreads();

    // LOO-6 EB_orig (mode = 0)
    for (int j = 0; j < 6; ++j) {
        fit_eb_pass(
            y_cal, x_r, b_r, n_ent, n0, n1, n2, j, 0,
            mean_x, sxx, u_arr, s2_arr, v_arr, pred_m, pred_sd, s_red
        );
        for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
            sort_buf[j * n_ent + i] = (y_cal[i * 6 + j] - pred_m[i]) / pred_sd[i];
        }
        __syncthreads();
    }
    for (int i = tid + 6 * n_ent; i < sort_len; i += BLOCK_SIZE) {
        sort_buf[i] = DBL_MAX_VAL;
    }
    __syncthreads();
    bitonic_sort(sort_buf, sort_len);
    int rank = (int)ceil(0.95 * (double)(6 * n_ent + 1)) - 1;
    double crit = sort_buf[rank];
    __syncthreads();

    fit_eb_pass(
        y_cal, x_r, b_r, n_ent, n0, n1, n2, -1, 0,
        mean_x, sxx, u_arr, s2_arr, v_arr, pred_m, pred_sd, s_red
    );
    int h0 = 0, h1 = 0, h2 = 0;
    for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
        double q95 = pred_m[i] + crit * pred_sd[i];
        if (y_eval[i] > q95) {
            int bi = b_r[i];
            if (bi == 0) ++h0;
            else if (bi == 1) ++h1;
            else ++h2;
        }
    }
    double sh0 = block_sum((double)h0, s_red);
    double sh1 = block_sum((double)h1, s_red);
    double sh2 = block_sum((double)h2, s_red);
    if (tid == 0) {
        out_hits[bid_local * 3 + 0] = (int)sh0;
        out_hits[bid_local * 3 + 1] = (int)sh1;
        out_hits[bid_local * 3 + 2] = (int)sh2;
    }
}

// -----------------------------------------------------------------------------
// P3.1c kernel: 1 block = 1 (rep_offset, block_idx)
// Scenarios:
//   0: binary_static        3: cont_plus_local_shock
//   1: continuous_static    4: id_shock_interaction
//   2: time_varying_drift   5: global_pulse_stress
// Methods:
//   0: EB_orig   1: EB_group   2: EB_shrink10   3: EB_shrink5   4: EB_smyth   5: oracle
// -----------------------------------------------------------------------------
extern "C" __global__ void p31c_kernel(
    const double *x_logd,     // [batch_reps, n_ent]
    const int *bucket,        // [batch_reps, n_ent]
    const double *mu_base,    // [batch_reps, n_ent]
    const double *v_base,     // [batch_reps, n_ent]
    const double *h_arr,      // [batch_reps, n_ent]
    const double *theta_arr,  // [batch_reps, n_ent]
    const double *scale_arr,  // [batch_reps, 48, n_ent, 2]  (cal_scale, eval_scale)
    const double *mean_x_arr, // [batch_reps]
    const double *sxx_arr,    // [batch_reps]
    double *work_y,           // [batch_reps * 48, n_ent * 7]
    double *work_ent,         // [batch_reps * 48, n_ent * 5]
    // Outputs (for one nested size n_ent, n2=13 or 23)
    int *out_hits,            // [batch_reps, 48, 6, 3]  (null hits per bucket)
    int *out_pos25,           // [batch_reps, 48, 6, 3]  (delta=0.25 hits per bucket)
    int *out_pos40,           // [batch_reps, 48, 6, 3]  (delta=0.40 hits per bucket)
    unsigned char *out_hub_flags, // [batch_reps, 48, 6, n2]
    unsigned char *out_hub_p25,   // [batch_reps, 48, 6, n2]
    unsigned char *out_hub_p40,   // [batch_reps, 48, 6, n2]
    unsigned char *out_hub_shock_cal, // [batch_reps, 48, n2]  (any cal pair shocked)
    unsigned char *out_hub_shock_ev,  // [batch_reps, 48, n2]  (eval pair shocked)
    double *out_auroc25,      // [batch_reps, 48, 6]
    double *out_auroc40,      // [batch_reps, 48, 6]
    double *out_qerr,         // [batch_reps, 48, 6]  (mean q - oracle on hubs)
    int *out_clip,            // [batch_reps, 48]
    int n_ent, int n0, int n1, int n2, int n_stride,
    double v0, int scenario, int g, int rep_start, unsigned int seed
) {
    __shared__ double sort_buf[4096];
    __shared__ double s_red[BLOCK_SIZE];
    __shared__ double pair_ev[7];
    __shared__ double pair_phi[7];
    __shared__ double pair_q[7];
    __shared__ double pair_cbg[7];
    __shared__ double s_ab;
    __shared__ double s_null_hub[23];
    __shared__ double s_p25_hub[23];
    __shared__ double s_p40_hub[23];

    int tid = threadIdx.x;
    int bid_local = blockIdx.x;
    int r_loc = bid_local / 48;
    int blk = bid_local % 48;
    int r_abs = rep_start + r_loc;
    int sort_len = (6 * n_ent <= 2048) ? 2048 : 4096;

    const double *x_r = x_logd + r_loc * n_stride;
    const int *b_r = bucket + r_loc * n_stride;
    const double *mu_r = mu_base + r_loc * n_stride;
    const double *v_r = v_base + r_loc * n_stride;
    const double *h_r = h_arr + r_loc * n_stride;
    const double *th_r = theta_arr + r_loc * n_stride;
    const double *sc_rb = scale_arr + ((size_t)bid_local * n_stride * 2);
    double mean_x = mean_x_arr[r_loc];
    double sxx = sxx_arr[r_loc];

    double *y_all = work_y + (size_t)bid_local * n_stride * 7;
    double *y_cal = y_all;
    double *y_eval = y_all + n_ent * 6;
    double *u_arr = work_ent + (size_t)bid_local * n_stride * 5;
    double *s2_arr = u_arr + n_ent;
    double *v_arr = s2_arr + n_ent;
    double *pred_m = v_arr + n_ent;
    double *pred_sd = pred_m + n_ent;

    unsigned int key0 = seed ^ (unsigned int)(g * 2654435761u) ^ 0x511C0000u;
    unsigned int key1 = (unsigned int)(r_abs * 2246822519u) ^ (unsigned int)(blk * 3266489917u) ^ 0xB031C001u;

    if (tid == 0) {
        unsigned int o0, o1, o2, o3;
        philox4x32_10(0u, 0u, 0u, 0u, key0, key1, o0, o1, o2, o3);
        s_ab = sqrt(0.1 * v0) * std_normal_single(o0, o1);
        for (int j = 0; j < 7; ++j) {
            unsigned int p0, p1, p2, p3;
            philox4x32_10((unsigned int)(j + 1), 1u, 0u, 0u, key0, key1, p0, p1, p2, p3);
            pair_cbg[j] = std_normal_single(p0, p1);
            double u_ev = u01_open(p2);
            pair_phi[j] = u01_open(p3);
            if (scenario == 3 || scenario == 4) {
                pair_ev[j] = (u_ev < 0.08) ? 1.0 : 0.0;
                pair_q[j] = draw_beta_15_25((unsigned int)(j + 1), 3u, 0u, 0u, key0, key1);
            } else if (scenario == 5) {
                pair_ev[j] = (u_ev < 0.02) ? 1.0 : 0.0;
                pair_q[j] = 0.0;
            } else {
                pair_ev[j] = 0.0;
                pair_q[j] = 0.0;
            }
        }
    }
    __syncthreads();

    const double sqrt02 = sqrt(0.2);
    const double sqrt08 = sqrt(0.8);
    const double sd_p02 = sqrt(0.02 * 0.98);
    const double sd_p03 = sqrt(0.03 * 0.97);
    const double inv_sqrt2 = 0.70710678118654752440;
    bool has_shock = (scenario >= 3);

    int loc_clip = 0;
    for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
        int bi = b_r[i];
        double vi_base = v_r[i];
        double sc_cal = sc_rb[i * 2 + 0];
        double sc_ev = sc_rb[i * 2 + 1];
        double rho = 0.35;
        if (has_shock) {
            rho = (bi == 0) ? 0.20 : ((bi == 1) ? 0.35 : 0.70);
            if (scenario == 4) {
                double phi_h = 0.5 * erfc(-h_r[i] * inv_sqrt2);
                rho += 0.19 * (2.0 * phi_h - 1.0);
            }
        }
        double base_mu = mu_r[i] + s_ab;
        double thi = th_r[i];
        int any_cal_sh = 0;
        int ev_sh = 0;

        for (int j = 0; j < 7; ++j) {
            unsigned int o0, o1, o2, o3;
            philox4x32_10((unsigned int)i, (unsigned int)j, 20u, 0u, key0, key1, o0, o1, o2, o3);
            double e_ij = std_normal_single(o0, o1);
            double sc_j = (j < 6) ? sc_cal : sc_ev;
            double vi = vi_base * sc_j;
            double c_term = pair_cbg[j];
            if (has_shock) {
                double z_sh = 0.0;
                int hit_m = 0;
                if (scenario == 3 || scenario == 4) {
                    double cd = circ_dist(thi, pair_phi[j]);
                    hit_m = (pair_ev[j] > 0.5 && cd <= 0.5 * pair_q[j]) ? 1 : 0;
                    z_sh = ((double)hit_m - 0.03) / sd_p03;
                } else {
                    hit_m = (pair_ev[j] > 0.5) ? 1 : 0;
                    z_sh = ((double)hit_m - 0.02) / sd_p02;
                }
                if (j < 6) any_cal_sh |= hit_m;
                else ev_sh = hit_m;
                c_term = sqrt02 * pair_cbg[j] + sqrt08 * z_sh;
            }
            double y = base_mu + sqrt(vi * rho) * c_term + sqrt(vi * (1.0 - rho)) * e_ij;
            if (y < LOG_L) { y = LOG_L; ++loc_clip; }
            else if (y > LOG_U) { y = LOG_U; ++loc_clip; }
            if (j < 6) y_cal[i * 6 + j] = y;
            else y_eval[i] = y;
        }
        if (bi == 2) {
            int hi = i - n0 - n1;
            out_hub_shock_cal[bid_local * n2 + hi] = (unsigned char)any_cal_sh;
            out_hub_shock_ev[bid_local * n2 + hi] = (unsigned char)ev_sh;
        }
    }
    double tot_clip = block_sum((double)loc_clip, s_red);
    if (tid == 0) out_clip[bid_local] = (int)tot_clip;
    __syncthreads();

    // Evaluate all 6 methods
    for (int m = 0; m < 6; ++m) {
        double crit = Z95;
        if (m < 5) {
            for (int j = 0; j < 6; ++j) {
                fit_eb_pass(
                    y_cal, x_r, b_r, n_ent, n0, n1, n2, j, m,
                    mean_x, sxx, u_arr, s2_arr, v_arr, pred_m, pred_sd, s_red
                );
                for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
                    sort_buf[j * n_ent + i] = (y_cal[i * 6 + j] - pred_m[i]) / pred_sd[i];
                }
                __syncthreads();
            }
            for (int i = tid + 6 * n_ent; i < sort_len; i += BLOCK_SIZE) {
                sort_buf[i] = DBL_MAX_VAL;
            }
            __syncthreads();
            bitonic_sort(sort_buf, sort_len);
            int rank = (int)ceil(0.95 * (double)(6 * n_ent + 1)) - 1;
            crit = sort_buf[rank];
            __syncthreads();
            fit_eb_pass(
                y_cal, x_r, b_r, n_ent, n0, n1, n2, -1, m,
                mean_x, sxx, u_arr, s2_arr, v_arr, pred_m, pred_sd, s_red
            );
        }

        int n_h[3] = {0, 0, 0};
        int p25_h[3] = {0, 0, 0};
        int p40_h[3] = {0, 0, 0};
        double loc_qerr = 0.0;

        for (int i = tid; i < n_ent; i += BLOCK_SIZE) {
            double sc_ev = sc_rb[i * 2 + 1];
            double q_ora = mu_r[i] + s_ab + Z95 * sqrt(v_r[i] * sc_ev);
            double q = (m == 5) ? q_ora : (pred_m[i] + crit * pred_sd[i]);
            double yn = y_eval[i];
            double y25 = fmin(yn + 0.25, LOG_U);
            double y40 = fmin(yn + 0.40, LOG_U);
            int fn = (yn > q) ? 1 : 0;
            int f25 = (y25 > q) ? 1 : 0;
            int f40 = (y40 > q) ? 1 : 0;
            int bi = b_r[i];
            n_h[bi] += fn;
            p25_h[bi] += f25;
            p40_h[bi] += f40;
            if (bi == 2) {
                int hi = i - n0 - n1;
                size_t fidx = ((size_t)bid_local * 6 + m) * n2 + hi;
                out_hub_flags[fidx] = (unsigned char)fn;
                out_hub_p25[fidx] = (unsigned char)f25;
                out_hub_p40[fidx] = (unsigned char)f40;
                s_null_hub[hi] = yn - q;
                s_p25_hub[hi] = y25 - q;
                s_p40_hub[hi] = y40 - q;
                loc_qerr += (q - q_ora);
            }
        }
        double sh0 = block_sum((double)n_h[0], s_red);
        double sh1 = block_sum((double)n_h[1], s_red);
        double sh2 = block_sum((double)n_h[2], s_red);
        double sp25_0 = block_sum((double)p25_h[0], s_red);
        double sp25_1 = block_sum((double)p25_h[1], s_red);
        double sp25_2 = block_sum((double)p25_h[2], s_red);
        double sp40_0 = block_sum((double)p40_h[0], s_red);
        double sp40_1 = block_sum((double)p40_h[1], s_red);
        double sp40_2 = block_sum((double)p40_h[2], s_red);
        double sqerr = block_sum(loc_qerr, s_red);

        if (tid == 0) {
            size_t oidx = ((size_t)bid_local * 6 + m) * 3;
            out_hits[oidx + 0] = (int)sh0;
            out_hits[oidx + 1] = (int)sh1;
            out_hits[oidx + 2] = (int)sh2;
            out_pos25[oidx + 0] = (int)sp25_0;
            out_pos25[oidx + 1] = (int)sp25_1;
            out_pos25[oidx + 2] = (int)sp25_2;
            out_pos40[oidx + 0] = (int)sp40_0;
            out_pos40[oidx + 1] = (int)sp40_1;
            out_pos40[oidx + 2] = (int)sp40_2;
            out_qerr[bid_local * 6 + m] = sqerr / (double)n2;

            // Exact Mann-Whitney AUROC on hub margin scores (null vs positive)
            double w25 = 0.0, w40 = 0.0;
            for (int a = 0; a < n2; ++a) {
                for (int b = 0; b < n2; ++b) {
                    if (s_p25_hub[a] > s_null_hub[b]) w25 += 1.0;
                    else if (s_p25_hub[a] == s_null_hub[b]) w25 += 0.5;
                    if (s_p40_hub[a] > s_null_hub[b]) w40 += 1.0;
                    else if (s_p40_hub[a] == s_null_hub[b]) w40 += 0.5;
                }
            }
            double denom = (double)(n2 * n2);
            out_auroc25[bid_local * 6 + m] = w25 / denom;
            out_auroc40[bid_local * 6 + m] = w40 / denom;
        }
        __syncthreads();
    }
}
