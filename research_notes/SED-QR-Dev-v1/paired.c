// CPython 3.11 SplitStream and scalar-order TransE-L2. Build without fast math or contraction.
// Vector lanes are independent sampling slots, never simultaneous SGD updates.
#include <stdint.h>
#include <math.h>
#include <string.h>
typedef uint32_t U;
typedef U V __attribute__((vector_size(32)));
typedef struct {U x[624],i;} MT;
static inline U next(MT *m){
    if(m->i>=624){
        for(int i=0;i<624;i++){
            U z=(m->x[i]&0x80000000u)|(m->x[(i+1)%624]&0x7fffffffu);
            m->x[i]=m->x[(i+397)%624]^(z>>1)^((z&1)*0x9908b0dfu);
        }
        m->i=0;
    }
    U z=m->x[m->i++];
    z^=z>>11; z^=(z<<7)&0x9d2c5680u; z^=(z<<15)&0xefc60000u;
    return z^(z>>18);
}
static inline V mix(V a,U f){return (a^(a>>30))*f;}
// Reproduce random.seed(getrandbits(128)) then getrandbits(k) for each proposal.
// First 128 draws need only the first, non-wrapping part of the new MT cycle.
static void slots(MT *prop,V *initial,V *words){
    V key[4],s[624];
    for(int l=0;l<8;l++){
        for(int j=0;j<4;j++)key[j][l]=next(prop);
    }
    V k[624]; for(int i=0;i<624;i++)k[i]=key[i%4]+(U)(i%4);
    for(int l=0;l<8;l++)if(!key[3][l]){
        int n=3;while(n>1 && !key[n-1][l])n--;
        for(int i=0;i<624;i++)k[i][l]=key[i%n][l]+i%n;
    }
    V last=initial[0];
    for(int i=1;i<624;i++)last=s[i]=(initial[i]^mix(last,1664525u))+k[i-1];
    last=s[1]=(s[1]^mix(last,1664525u))+k[623];
    for(int i=2;i<624;i++)last=s[i]=(s[i]^mix(last,1566083941u))-(U)i;
    s[1]=(s[1]^mix(last,1566083941u))-1u;
    s[0]=(V){0}+0x80000000u;
    for(int i=0;i<128;i++){
        V y=(s[i]&0x80000000u)|(s[i+1]&0x7fffffffu);
        V z=s[i+397]^(y>>1)^((y&1u)*0x9908b0dfu);
        z^=z>>11; z^=(z<<7)&0x9d2c5680u; z^=(z<<15)&0xefc60000u;
        words[i]=z^(z>>18);
    }
}
static inline double norm(double *v){
    double acc=0;
    for(int i=0;i<64;i++)acc+=v[i]*v[i];
    return sqrt(acc);
}
static inline void unit(double *v){
    double n=norm(v);
    for(int i=0;i<64;i++)v[i]=n<1e-12?0.:v[i]/n;
}
static inline void update(double *h,double *r,double *t,double *u,int head){
    double p[64],n[64];
    for(int i=0;i<64;i++){
        p[i]=h[i]+r[i]-t[i];
        n[i]=(head?u[i]:h[i])+r[i]-(head?t[i]:u[i]);
    }
    double dp=norm(p),dn=norm(n);
    if(2.+dp-dn<=0.)return;
    double a=1./fmax(dp,1e-12), b=1./fmax(dn,1e-12);
    for(int i=0;i<64;i++){
        double x=p[i]*a, y=n[i]*b;
        r[i]-=.01*(x-y);
        if(head){
            h[i]-=.01*x;u[i]+=.01*y;t[i]+=.01*x;t[i]-=.01*y;
        }else{
            h[i]-=.01*(x-y);t[i]+=.01*x;u[i]-=.01*y;
        }
    }
    unit(h);unit(t);unit(u);
}
typedef struct {
    int ne,nr,m;
    int *triples;
    double *e,*r;
} Model;
static U code(int h,int r,int t){return 1u+(((U)h*256u+r)*2048u+t);}
static U locate(U *table,U k){
    U i=(k*2654435761u)>>20;
    while(table[i] && table[i]!=k)i=(i+1)&4095;
    return i;
}
int fit(Model *m,int count,MT *rng){
    if(count<1||count>4)return -1;
    MT order[4],side=rng[1],prop=rng[2];
    int perm[4][2048],steps=0;
    U pos[4][4096]={0};
    V initial[624],words[128];
    initial[0]=(V){0}+19650218u;
    for(int j=1;j<624;j++)initial[j]=mix(initial[j-1],1812433253u)+(U)j;
    for(int i=0;i<count;i++){
        Model g=m[i];
        if(g.ne<2||g.ne>2048||g.nr>256||g.m<1||g.m>2048)return -2;
        order[i]=rng[0];
        if(g.m>steps)steps=g.m;
        for(int j=0;j<g.m;j++){
            int *t=g.triples+j*3;
            if((U)t[0]>=(U)g.ne||(U)t[1]>=(U)g.nr||(U)t[2]>=(U)g.ne)return -3;
            U k=code(t[0],t[1],t[2]);
            pos[i][locate(pos[i],k)]=k;
        }
    }
    for(int s=0;s<steps*400;s++){
        int l=s%8;
        if(!l)slots(&prop,initial,words);
        int head=(next(&side)>>31)==0; next(&side);
        for(int z=0;z<count;z++){
            Model g=m[z];
            if(s>=g.m*400)continue;
            int j=s%g.m;
            if(!j){
                for(int i=0;i<g.m;i++)perm[z][i]=i;
                for(int i=g.m-1;i>0;i--){
                    U r;do{r=next(&order[z])>>__builtin_clz((U)i+1);}while(r>(U)i);
                    int tmp=perm[z][i];perm[z][i]=perm[z][r];perm[z][r]=tmp;
                }
            }
            int *v=g.triples+3*perm[z][j];
            int h=v[0],r=v[1],t=v[2],w=0;
            for(int a=0;a<100;a++){
                int u;
                do{if(w>=128)return -4;u=words[w++][l]>>__builtin_clz((U)g.ne);}while(u>=g.ne);
                U k=code(head?u:h,r,head?t:u);
                if(u==(head?h:t)||pos[z][locate(pos[z],k)])continue;
                update(g.e+64*h,g.r+64*r,g.e+64*t,g.e+64*u,head);
                break;
            }
        }
    }
    return 0;
}
