// Translation unit extends frozen P3.5a. One CTA per context-block.
// P3.5b: hold calibration and drift IDs fixed. Background 1 Gaussian, 2 Student-t5.
__device__ double t5_noise(double z, int i, int j, unsigned k0, unsigned k1) {
    double chi = 0.;
    for (int h=0; h<5; ++h) {
        unsigned a,b,c,d;
        philox4x32_10(i,j,50+h,0,k0,k1,a,b,c,d);
        double v=std_normal_single(a,b);
        chi += v*v;
    }
    return z*sqrt(3./chi);
}

extern "C" __global__ __launch_bounds__(256,2) void pairs(
    const double *params, const int *bucket, const int *kt, const int *mix,
    double *work, double *out, int n0, int n1, int n2, int background,
    int g, int start, unsigned seed, double v0
) {
    __shared__ double buf[1024], red[BLOCK_SIZE], cut[2][3];
    __shared__ double bg[12], offset, phi, width, smooth, graded;
    int t=threadIdx.x, id=blockIdx.x, r=id/48, n=n0+n1+n2;
    int lengths[3]={n0,n1,n2}, bases[3]={0,n0,n0+n1};
    const double *x=params+r*(5*n+2), *mu=x+n, *v=mu+n, *h=v+n, *theta=h+n;
    double *cal=work+(size_t)id*16*n, *u=cal+6*n, *var=u+n, *vv=var+n;
    double *m=vv+n, *sd=m+n, *key=sd+n, *val=key+n, *gain=val+n, *z=gain+n;
    unsigned k0=seed ^ (g*2654435761u) ^ 0x511C0000u;
    unsigned k1=((r+start)*2246822519u) ^ ((id%48)*3266489917u) ^ 0xB035A001u;
    if (!t) {
        unsigned a,b,c,d;
        philox4x32_10(0,0,0,0,k0,k1,a,b,c,d);
        offset=sqrt(0.1*v0)*std_normal_single(a,b);
        for (int j=0;j<12;++j) {
            philox4x32_10(j+1,1,0,0,k0,k1,a,b,c,d);
            bg[j]=std_normal_single(a,b);
        }
    }
    __syncthreads();
    for (int i=t;i<n;i+=BLOCK_SIZE) {
        int bi=bucket[i];
        double rho=bi==0 ? .20 : (bi==1 ? .35 : .70);
        double vi=v[i]*exp(.55*h[i]-.5*.55*.55);
        double sc=sqrt(vi*rho), se=sqrt(vi*(1-rho));
        unsigned a,b,c,d;
        for (int j=0;j<6;++j) {
            philox4x32_10(i,j,20,0,k0,k1,a,b,c,d);
            double eps=std_normal_single(a,b);
            if (background==2) eps=t5_noise(eps,i,j,k0,k1);
            double common=sqrt(.2)*bg[j]-sqrt(.8)*.03/sqrt(.03*.97);
            double y=mu[i]+offset+sc*common+se*eps;
            cal[6*i+j]=fmax(LOG_L,fmin(LOG_U,y));
        }
        gain[i]=sc*sqrt(.8)/sqrt(.03*.97);
        philox4x32_10(i,99,30,0,k0,k1,a,b,c,d);
        key[i]=u01_open(a)+i*1e-15;
    }
    __syncthreads();
    fit_eb_pass(cal,x,bucket,n,n0,n1,n2,-1,4,theta[n],theta[n+1],u,var,vv,m,sd,red);
    int cfg[2]={69,mix[id]-1};
    for (int bi=0;bi<3;++bi) {
        int len=lengths[bi], p=1;
        while(p<len) p*=2;
        for(int i=t;i<p;i+=BLOCK_SIZE) buf[i]=i<len ? key[bases[bi]+i] : DBL_MAX_VAL;
        __syncthreads();
        bitonic_sort(buf,p);
        if(t<2) cut[t][bi]=buf[kt[3*((cfg[t]/3)%9)+bi]-1];
        __syncthreads();
    }
    // Reuse the same fitted posterior and intervention mask for each new shock.
    int shapes=background==1 ? 3 : 1;
    for (int pair=0;pair<6;++pair) {
        int j=6+pair;
        if (!t) {
            unsigned a,b,c,d;
            philox4x32_10(j+1,1,0,0,k0,k1,a,b,c,d);
            phi=u01_open(d);
            width=draw_beta_15_25(j+1,3,0,0,k0,k1);
            philox4x32_10(pair,0,61,0,k0,k1,a,b,c,d);
            smooth=fabs(std_normal_single(a,b))*sqrt(.375/(.15*sqrt(TWO_PI/2)*erf(.5/.15)));
            graded=(1+(int)(3*u01_open(c)))*.5/sqrt(7./6.);
        }
        __syncthreads();
        for (int i=t;i<n;i+=BLOCK_SIZE) {
            unsigned a,b,c,d;
            philox4x32_10(i,j,20,0,k0,k1,a,b,c,d);
            double eps=std_normal_single(a,b);
            if (background==2) eps=t5_noise(eps,i,j,k0,k1);
            double rho=bucket[i]==0 ? .20 : (bucket[i]==1 ? .35 : .70);
            double vi=v[i]*exp(.55*h[i]-.5*.55*.55);
            double common=sqrt(.2)*bg[j]-sqrt(.8)*.03/sqrt(.03*.97);
            val[i]=mu[i]+offset+sqrt(vi*rho)*common+sqrt(vi*(1-rho))*eps;
        }
        for (int row=0;row<3*shapes;++row) {
            int shape=row/3, reg=row%3-1;
            for(int i=t;i<n;i+=BLOCK_SIZE) {
                double dist=circ_dist(theta[i],phi);
                double amp=(dist<=width*.5) ? 1. : 0.;
                if(shape==1) amp=smooth*exp(-.5*(dist/.15)*(dist/.15));
                if(shape==2) amp*=graded;
                double y=val[i]+amp*gain[i];
                y=fmax(LOG_L,fmin(LOG_U,y));
                if(reg>=0) {
                    int code=cfg[reg], pat=code%3, bi=bucket[i];
                    if ((pat==0 || (pat==1 && bi==2) || (pat==2 && bi==0)) && key[i]<=cut[reg][bi]) {
                        double dose=code<27 ? .10 : (code<54 ? .25 : .40);
                        y=fmin(LOG_U,y+dose);
                    }
                }
                z[i]=(y-m[i])/sd[i];
            }
            __syncthreads();
            compute_18_features(z,sd,bucket,n0,n1,n2,buf,red,out+(((size_t)id*6+pair)*3*shapes+row)*18);
        }
    }
}
