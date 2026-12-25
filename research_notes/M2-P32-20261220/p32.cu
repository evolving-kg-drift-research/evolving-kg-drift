// Appended to the registered P3c translation unit. One CTA per simulated block.
// Integral quarter weights avoid rounding when the quantile is on a boundary.
__device__ double weighted(double *sorted, double *raw, int *weights, int n, double *red) {
    int mass = 0;
    for (int j=0; j<6; ++j) mass += n*weights[j];
    int lo=0, hi=6*n-1;
    while (lo<hi) {
        int mid=(lo+hi)/2, sum=0;
        for (int i=threadIdx.x; i<6*n; i+=BLOCK_SIZE)
            if (raw[i]<=sorted[mid]) sum += weights[i/n];
        int count = (int)block_sum(sum,red);
        if (20*count >= 19*(mass+4)) hi=mid;
        else lo=mid+1;
    }
    return sorted[lo];
}

__device__ double auc_count(double *a,int n,double v) {
    int l=0, r=n;
    while (l<r) {
        int m=(l+r)/2;
        if (a[m]<v) l=m+1;
        else r=m;
    }
    int left=l;
    r=n;
    while (l<r) {
        int m=(l+r)/2;
        if (a[m]<=v) l=m+1;
        else r=m;
    }
    return 0.5*(left+l);
}

extern "C" __global__ void study32(
    const double *params, const int *bucket, double *work, double *stats,
    unsigned char *flags, int n0,int n1,int n2,int scene,int arm,int g,
    int start,unsigned int seed,double v0
) {
    __shared__ double buf[4096],red[BLOCK_SIZE],bg[7],phi[7],width[7],offset;
    __shared__ int event[7],weights[6];
    int t=threadIdx.x, id=blockIdx.x, b=id%48, r=id/48;
    int n=n0+n1+n2, sort_n=6*n<=2048 ? 2048 : 4096;
    const double *x=params+r*(5*n+2), *mu=x+n, *v=mu+n, *h=v+n, *theta=h+n;
    double mx=theta[n], sxx=theta[n+1];
    double *y=work+id*n*18, *ev=y+6*n, *u=ev+n, *var=u+n, *vv=var+n;
    double *m=vv+n,*sd=m+n,*raw=sd+n;
    double *out=stats+id*47;
    unsigned int k0=seed ^ (g*2654435761u) ^ 0x511C0000u;
    unsigned int k1=((r+start)*2246822519u) ^ (b*3266489917u) ^ 0xB031C001u;
    if (t==0) {
        unsigned int a,c,d,f;
        philox4x32_10(0,0,0,0,k0,k1,a,c,d,f);
        offset=sqrt(0.1*v0)*std_normal_single(a,c);
        int chosen=(int)(6*u01_open(d));
        for (int j=0;j<7;++j) {
            philox4x32_10(j+1,1,0,0,k0,k1,a,c,d,f);
            bg[j]=std_normal_single(a,c);
            phi[j]=u01_open(f);
            width[j]=scene==5 ? 1.0 : draw_beta_15_25(j+1,3,0,0,k0,k1);
            event[j]=arm==4 ? (u01_open(d)<(scene==5 ? 0.02 : 0.08))
                : (j==6 ? arm%2 : (arm>=2 && j==chosen));
        }
    }
    __syncthreads();
    int clipped=0;
    for (int i=t;i<n;i+=BLOCK_SIZE) {
        double rho=bucket[i]==0 ? 0.20 : (bucket[i]==1 ? 0.35 : 0.70);
        if (scene==4) rho+=0.19*(erfc(-h[i]/sqrt(2.0))-1.0);
        double vi=v[i]*exp(0.55*h[i]-0.5*0.55*0.55);
        double p=scene==5 ? 0.02 : 0.03;
        for (int j=0;j<7;++j) {
            unsigned int a,c,d,f;
            philox4x32_10(i,j,20,0,k0,k1,a,c,d,f);
            int hit=event[j] && circ_dist(theta[i],phi[j])<=0.5*width[j];
            double z=(hit-p)/sqrt(p*(1-p));
            double val=mu[i]+offset+sqrt(vi*rho)*(sqrt(0.2)*bg[j]+sqrt(0.8)*z)
                       +sqrt(vi*(1-rho))*std_normal_single(a,c);
            clipped+=(val<LOG_L || val>LOG_U);
            val=fmax(LOG_L,fmin(LOG_U,val));
            if (j<6) y[i*6+j]=val;
            else ev[i]=val;
        }
    }
    double total=block_sum(clipped,red);
    if (!t) out[46]=total;
    double crit=0.0, alt=0.0;
    for (int method=0;method<3;++method) {
        int mode=method==0 ? 1 : 4;
        if (method<2) {
            for (int j=0;j<6;++j) {
                fit_eb_pass(y,x,bucket,n,n0,n1,n2,j,mode,mx,sxx,u,var,vv,m,sd,red);
                int tail=0;
                for (int i=t;i<n;i+=BLOCK_SIZE) {
                    double z=(y[6*i+j]-m[i])/sd[i];
                    buf[j*n+i]=raw[j*n+i]=z;
                    tail+=(z>2.0);
                }
                int count=(int)block_sum(tail,red);
                if (!t) weights[j]=5*count>n ? 1 : 4;
            }
            for (int i=6*n+t;i<sort_n;i+=BLOCK_SIZE) buf[i]=DBL_MAX_VAL;
            __syncthreads();
            bitonic_sort(buf,sort_n);
            crit=buf[(19*(6*n+1)+19)/20-1];
            if (method==1) {
                int reduced=0;
                for (int j=0;j<6;++j) reduced+=weights[j]==1;
                if (!t) out[45]=reduced;
                alt=reduced ? weighted(buf,raw,weights,n,red) : crit;
            }
            __syncthreads();
            fit_eb_pass(y,x,bucket,n,n0,n1,n2,-1,mode,mx,sxx,u,var,vv,m,sd,red);
        } else crit=alt;

        for (int group=0;group<3;++group) {
            int len=group==0 ? n0 : (group==1 ? n1 : n2);
            int base=group==0 ? 0 : (group==1 ? n0 : n0+n1);
            int size=1;
            while (size<len) size*=2;
            int counts[3]={0,0,0};
            for (int a=t;a<size;a+=BLOCK_SIZE) {
                if (a>=len) { buf[a]=DBL_MAX_VAL; continue; }
                int i=base+a;
                double q=m[i]+crit*sd[i];
                buf[a]=ev[i]-q;
                counts[0]+=ev[i]>q;
                counts[1]+=fmin(LOG_U,ev[i]+0.25)>q;
                counts[2]+=fmin(LOG_U,ev[i]+0.40)>q;
                if (group==2) flags[(id*3+method)*n2+a]=ev[i]>q;
            }
            __syncthreads();
            bitonic_sort(buf,size);
            double w25=0,w40=0;
            for (int a=t;a<len;a+=BLOCK_SIZE) {
                int i=base+a;
                double q=m[i]+crit*sd[i];
                w25+=auc_count(buf,len,fmin(LOG_U,ev[i]+0.25)-q);
                w40+=auc_count(buf,len,fmin(LOG_U,ev[i]+0.40)-q);
            }
            double *dest=out+15*method+5*group;
            for (int j=0;j<3;++j) {
                double cnt=block_sum(counts[j],red);
                if (!t) dest[j]=cnt;
            }
            double a25=block_sum(w25,red),a40=block_sum(w40,red);
            if (!t) {dest[3]=a25/(len*len); dest[4]=a40/(len*len);}
        }
    }
}
