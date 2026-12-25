import os,sys
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[k]="1"
sys.dont_write_bytecode=True
sys.path.insert(0,"/home/user/oso-research/orchestration-bench"); sys.path.insert(0,os.path.dirname(__file__))
import numpy as np
from orchbench import score
S=(3,4,6,9,13,19,28,40); LOG=np.log2(S); UNIT=(LOG[-1]-LOG[0])/7
C=score._curves(S); LP,LQ=C[-2],C[-1]
AT={q:score._crossings(S,q) for q in (.5,.8)}
SORT={q:AT[q][0][AT[q][1]] for q in AT}
CELL=np.rint(np.clip(SORT[.5],0,7)*20).astype(int); CUT=np.searchsorted(CELL,np.arange(141)); HAS=np.diff(np.r_[CUT,len(CELL)])>0
xpos=lambda n:(np.log2(n)-LOG[0])/UNIT
def scale(w,mis,guard):
    """as score.Fit; returns the factor on the raw log-likelihood"""
    f=4/max(mis,4) if guard else 1.
    w=w*f; k=1.
    while (v:=np.exp(w)).sum()**2<200*(v@v): w=w*.8;k*=.8
    return f,k,w,v
def one(wins,runs):
    w=wins.astype(np.float32)@LP+(runs-wins).astype(np.float32)@LQ
    sh=np.clip(wins/runs,1e-12,1-1e-12); mis=2*(wins@np.log(sh)+(runs-wins)@np.log1p(-sh)-w.max())
    return w-w.max(),mis
def study(wins,runs,truths):
    """-> f,k,k0; need[q] = drop in log-lik (guarded) at which the truth enters; prof = profile over 141 cells (guarded, unguarded)"""
    raw,mis=one(wins,runs); f,k,w,v=scale(raw,mis,True); _,k0,w0,_=scale(raw,mis,False)
    out={"f":f,"k":k,"k0":k0,"mis":mis}
    for tag,ww in (("g",w),("u",w0)):
        for q,t in truths.items():
            s=ww[AT[q][1]]; i=np.searchsorted(SORT[q],xpos(t))
            out[tag,q]=-min(s[:i].max(initial=-99),s[i:].max(initial=-99))
            if q==.5:
                p=np.full(141,-99.); p[HAS]=np.maximum.reduceat(s,CUT[HAS]); out[tag,"prof"]=p
                for F in (.8,1,1.25):
                    n=SORT[q][s>=-F*1.9207]; out[tag,"w",F]=min(n[-1],7)-max(n[0],0)
    a,o=AT[.5]; m=score._quantile(a,o,v/v.sum(),.5); out["mid"]=np.clip(m,0,7)-xpos(truths[.5])
    return out
def pair(A,B):
    """drop needed to undo 'a wins' and 'b wins' (larger = surer)"""
    ca=np.maximum.accumulate(A); cb=np.maximum.accumulate(B)
    return -(ca+B).max(), -(cb+A).max()        # a wins if no pair with a<=b is allowed: max over i<=j A_i+B_j
