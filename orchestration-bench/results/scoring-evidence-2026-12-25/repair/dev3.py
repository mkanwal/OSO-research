"""The repo's score.py as it is. dev3.py <curve set> <trials> <misfit limits> [name filter]"""
import os,sys
os.environ["OPENBLAS_NUM_THREADS"]="1"
sys.path.insert(0,"/home/user/oso-research/orchestration-bench"); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pickle, time
from multiprocessing import Pool
if os.environ.get("PREV"): import score_25fcb7b as M; CMP=lambda a,b:M.compare(a,b,.5,.975,RNG)
else: from orchbench import score as M; CMP=lambda a,b:M.compare(a,b,.5,.975)
RNG=np.random.default_rng(99)
from curves import C as REV, S, U, r, drops, drop, truth
STEPS=tuple(int(x) for x in S); DES=[(5,0),(5,40),(20,0),(100,0)]
ll0=lambda w,n: float(sum(a*np.log(a/m) for x,m in zip(w,n) for a in(x,m-x) if a>0))
def fit(w,n,lim):
    f=M.Fit(STEPS,w,n)
    if lim:
        *_,p,lp,lq=M._curves(STEPS); best=float((w.astype(np.float32)@lp+(n-w).astype(np.float32)@lq).max()); D=2*(ll0(w,n)-best)
        if D>lim:
            g=object.__new__(M.Fit); g.steps=f.steps; k=lim/D; ww=(w.astype(np.float32)@lp+(n-w).astype(np.float32)@lq)*k; ww-=ww.max()
            while (v:=np.exp(ww)).sum()**2<M.AT_LEAST*(v@v): ww*=.8
            g._weight,g._log=v/v.sum(),ww; return g
    return f
def one(job):
    name,each,extra,T,seed=job; f=CUR[name]; rng=np.random.default_rng([seed,each,extra,sum(map(ord,name))]); p=np.asarray(f(S),float); t={q:truth(f,q) for q in(.5,.8)}; res=[]
    tt=t[.5][0]
    refs={"gap0":drop(S,tt,2),"gap0s":drop(S,tt,5),"gap0p":.5**(S/tt),"up1":np.asarray(f(S/1.4477),float)}
    def obs(p,lim):
        n=np.full(8,each); w=rng.binomial(n,p)
        for _ in range(extra//5):
            i=M.next_rung(STEPS,w,n); n[i]+=5; w[i]+=rng.binomial(5,p[i])
        return [fit(w,n,l) for l in lim]
    for _ in range(T):
        F=obs(p,LIM); row={}
        R={k:obs(pp,LIM) for k,pp in refs.items()}
        for i,l in enumerate(LIM):
            for q in(.5,.8):
                if t[q][1]!="on": continue
                c=F[i].crossing(q); tx=r(t[q][0],3); a,m,b=(max(r(max(v,1e-9),3),-3) for v in(c.lo,c.steps,c.hi))
                row[q,f"L{l}"]=(a-1e-9<=tx<=b+1e-9,min(b,8)-max(a,-1),max(a-tx,tx-b)>.25); row[q,"bias",f"L{l}"]=min(m,10)-tx
            for k in refs: row[k,f"L{l}"]=CMP(F[i],R[k][i]).winner
        res.append(row)
    return job[:3],res
which=sys.argv[1] if len(sys.argv)>1 else ""
LIM=[int(x) for x in sys.argv[3].split(",")] if len(sys.argv)>3 else [0]
if which=="fresh": from fresh import curves; CUR=curves(40,20261225)
elif which=="fresh3": from fresh import curves; CUR=curves(30,31415)
elif which=="fresh2": from fresh import curves; CUR=curves(24,777); DES=[(20,0),(100,0)]
elif which:
    from dev2 import curveset; CUR=curveset()
    if len(sys.argv)>4: CUR={k:v for k,v in CUR.items() if any(x in k for x in sys.argv[4].split(","))}
if __name__=="__main__":
    T=int(sys.argv[2]); from collections import defaultdict; D=defaultdict(list); t0=time.time()
    jobs=[(k,*d,T//4,s) for k in CUR for d in DES for s in range(1,5)]
    with Pool(4) as P:
        for i,(k,res) in enumerate(P.imap_unordered(one,jobs)):
            D[k]+=res
            if i%80==0: print(i,len(jobs),round(time.time()-t0),flush=True)
    pickle.dump(dict(D),open(f"d3{os.environ.get('PREV','')}-{which}{'-'+str(len(CUR))}.pkl","wb")); print("done",round(time.time()-t0))
