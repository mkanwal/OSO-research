import os
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[k]="1"
import sys; sys.dont_write_bytecode=True
sys.path.insert(0,"/home/user/oso-research/orchestration-bench")
import numpy as np
from statistics import NormalDist
from orchbench import score
R=(3,4,6,9,13,19,28,40); X=np.log2(R); UNIT=(X[-1]-X[0])/7; XX=(X-X[0])/UNIT
Z=NormalDist().inv_cdf(0.9875)
def expo(shift,p=.95,steps=R): return p**(np.array(steps,float)*2**(-UNIT*shift))
def logi(k,c,steps=R): return 1/(1+np.exp(k*((np.log2(steps)-X[0])/UNIT-c)))
def lr(fa,fb,q=.5):
    """Loglik gap to the best pair that does not say a>b, and that does not say b>a, plus the crossing curves' cells."""
    _,_,top,*_=score._curves(R); at=score._crossings(R,q)[0]
    key=lr.key.get(q)
    if key is None:
        k=np.rint(np.clip(at,0,top)*score.CELLS).astype(int); o=np.argsort(k,kind="stable"); st=np.flatnonzero(np.r_[True,np.diff(k[o])>0])
        key=lr.key[q]=(o,st,k[o][st],top*score.CELLS+1)
    return _lr(fa._log,fb._log,key)
lr.key={}
def _lr(la,lb,key):
    o,st,cells,m=key; best=np.full((2,m),-np.inf)
    for r,l in zip(best,(la,lb)): r[cells]=np.maximum.reduceat(l[o],st)
    up=np.maximum.accumulate(best,1)            # best at <= i
    # a not above b: i<=j ; b not above a: j<=i
    return -(up[0]+best[1]).max(), -(up[1]+best[0]).max()
_s={}
def lr_sum(fa,fb,cell=.05):
    if "k" not in _s:
        S=fa._p.sum(0); k=np.rint(S/cell).astype(int); o=np.argsort(k,kind="stable"); st=np.flatnonzero(np.r_[True,np.diff(k[o])>0])
        _s["k"]=(o,st,k[o][st],int(8/cell)+1)
    return _lr(fa._log,fb._log,_s["k"])
_f={}
def fit(w,n):
    key=(tuple(w),tuple(np.broadcast_to(n,8)))
    return score.Fit(R,key[0],key[1])
def se2(w,n,kind="trial"):
    if kind=="trial": p=(w+.5)/(n+1); return (p*(1-p)/n).sum(-1)
    if kind=="n-1": p=(w+.5)/(n+1); return (p*(1-p)/(n-1)).sum(-1)
    if kind=="plus1": p=(w+1)/(n+2); return (p*(1-p)/n).sum(-1)
    if kind=="raw": p=w/n; return (p*(1-p)/(n-1)).sum(-1)
