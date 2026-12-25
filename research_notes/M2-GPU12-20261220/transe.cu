// Exactly one block per independent model and one lane per coordinate.
__device__ double norm64(double x, double *buf) {
    int i = threadIdx.x;
    buf[i] = x*x;
    __syncthreads();
    if (i == 0) {
        double hi = 0., lo = 0.;
        for (int j = 0; j < 64; ++j) {
            double y = buf[j], t = hi+y;
            lo += hi >= y ? (hi-t)+y : (y-t)+hi;
            hi = t;
        }
        buf[0] = sqrt(hi+lo);
    }
    __syncthreads();
    double result = buf[0];
    __syncthreads(); // All lanes must read the result before reuse.
    return result;
}

extern "C" __global__ void train(double *E, double *R, const int *slots,
                                 double *loss, int ne, int nr, int epochs,
                                 int edges, int start, int stop) {
    __shared__ double buf[64];
    int m = blockIdx.x, i = threadIdx.x;
    E += m*ne*64+i;
    R += m*nr*64+i;
    slots += m*epochs*edges*5;
    loss += m*epochs;
    double total = 0.;
    for (int k = start; k < stop; ++k) {
        const int *s = slots+5*k;
        int h = s[0]*64, r = s[1]*64, t = s[2]*64, head = s[3], c = s[4]*64;
        if (s[4] >= 0) {
            int a = head ? c : h, b = head ? t : c;
            double p = E[h]+R[r]-E[t], q = E[a]+R[r]-E[b];
            double u = norm64(p,buf), v = norm64(q,buf);
            double delta = 2.+u-v;
            if (delta > 0.) {
                total += delta;
                double x = p*(1./fmax(u,1e-12)), y = q*(1./fmax(v,1e-12));
                R[r] -= 0.01*(x-y);
                if (head) {
                    E[h] -= 0.01*x;
                    E[c] += 0.01*y;
                } else {
                    E[h] -= 0.01*(x-y);
                }
                E[t] += 0.01*x;
                E[b] -= 0.01*y;
                // A self-loop can require repeated normalization of the same row.
                for (int j = 0; j < 3; ++j) {
                    int w = j == 0 ? h : (j == 1 ? t : c);
                    double d = norm64(E[w],buf);
                    E[w] = d < 1e-12 ? 0. : E[w]/d;
                }
            }
        }
        if ((k+1)%edges == 0) {
            if (!i) loss[k/edges] = total/edges;
            total = 0.;
        }
    }
}
