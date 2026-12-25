"""Several ways to make an interval out of the same weights, on known curves. dev.py <trials> <out>"""
import os,sys
os.environ["OPENBLAS_NUM_THREADS"]="1"
sys.path.insert(0,"/home/user/oso-research/orchestration-bench"); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pickle, time
from multiprocessing import Pool
import score_b16 as M
from curves import C as REV, S, U, r, drops, drop, truth
STEPS=tuple(int(x) for x in S)
def curveset():
    W=pickle.load(open("worlds.pkl","rb")); out={}
    for w,cs in W.items():
        for k,(st,ra) in cs.items():
            if "pick" in k and "hard" not in w: continue
            out[f"W {w[:12]}/{k[:12]}"]=(lambda n,st=st,ra=ra:np.interp(n,st,ra))
    for h in (.2,.3,.36,.46,.54,.64): out[f"shelf {h}"]=drops((1-h,7,5),(h,27,5))
    return out|{k:f for k,f in REV.items() if truth(f,.5)[1]=="on"}
T0=time.time()
low,unit,top,finish,_,p,lp,lq=M._curves(STEPS)
at={q:M._crossings(STEPS,q) for q in(.5,.8)}
# cells of crossings for the profile: 0.05 rung wide, from -3 to top+5, first cell = never
def cell(a): return np.where(np.isinf(a),0,1+((np.clip(a,-3,top+5-1e-9)+3)/.05).astype(int))
NC=int((top+8)/.05)+1
order={}
for q in at:
    c=cell(at[q][0]); o=np.argsort(c,kind="stable"); order[q]=(o,np.searchsorted(c[o],np.arange(NC)),c)
mids=np.concatenate([[-np.inf],-3+.05*(np.arange(NC-1)+.5)])
def prof(w,q):
    o,st,c=order[q]; ends=np.append(st[1:],len(o)); out=np.maximum.reduceat(np.append(w[o],-np.inf),np.minimum(st,len(o)-0))
    out[st==ends]=-np.inf
    return out
def temper(w,n):
    w=w-w.max()
    while (v:=np.exp(w)).sum()**2<n*(v@v): w=w*.8
    return w,v/v.sum()
def post(v,q,lev): return M._quantile(*at[q],v,[(1-lev)/2,.5,(1+lev)/2])
def pint(P,crit):
    k=np.flatnonzero(P>-crit); lo,hi=mids[k[0]]-.025,mids[k[-1]]+.025
    return lo,hi
def ladder(P):   # profile cut to the ladder
    x=np.clip(mids,0,top); j=np.round(x/.05).astype(int); L=np.full(int(top/.05)+1,-np.inf); np.maximum.at(L,j,P); return L
def pwin(LA,LB,crit):
    a_le=np.maximum.accumulate(LA); b_ge=np.maximum.accumulate(LB[::-1])[::-1]
    if (a_le+b_ge).max()< -crit: return "a"
    a_ge=np.maximum.accumulate(LA[::-1])[::-1]; b_le=np.maximum.accumulate(LB)
    return "b" if (a_ge+b_le).max()< -crit else None
CRIT={"p1.9":(1.92,2.51),"p2.2":(1.92*1.15,2.51*1.15),"p2.4":(2.4,3.14)}
HOT={"d1":1.,"d1.25":1.25}
def dens(P,h):
    v=np.exp(P/h); v[0]*=20; return np.cumsum(v)/v.sum()       # the atom counts as one rung
def dq(F,q): return mids[np.minimum(np.searchsorted(F,q),len(mids)-1)]
def pwin2(v1,v2,rng,lev=.975):
    x,y=(np.clip(M._quantile(*at[.5],v,rng.random(6000)),0,top) for v in(v1,v2)); lo,hi=np.quantile(x-y,[(1-lev)/2,(1+lev)/2]); return "a" if lo>0 else "b" if hi<0 else None
def one(job):
    name,each,extra,trials,seed=job; f=CUR[name]; rng=np.random.default_rng([seed,each,extra,sum(map(ord,name))]); p=np.asarray(f(S),float)
    t={q:truth(f,q) for q in(.5,.8)}; tt=t[.5][0]; res=[]
    refs={"gap0":(drop(S,tt,2),"0"),"up1":(np.asarray(f(S/1.4477),float) ,"b")} if tt else {}
    def fitw(p,pre=None):
        n=np.full(8,each); w=rng.binomial(n,p)
        for _ in range(extra//5):
            i=M.next_rung(STEPS,w,n); n[i]+=5; w[i]+=rng.binomial(5,p[i])
        return temper(w.astype(np.float32)@lp+(n-w).astype(np.float32)@lq,200)
    for _ in range(trials):
        w,v=fitw(p); row={}
        for q in(.5,.8):
            if t[q][1]!="on": continue
            tx=r(t[q][0],3); P=prof(w,q); lo,mid,hi=post(v,q,.95); lo8,_,hi8=post(v,q,.99)
            iv={"now":(lo,hi),"99%":(lo8,hi8)}|{k:pint(P,c[0]) for k,c in CRIT.items()}
            for k,h in HOT.items():
                F=dens(P,h); a,m,b=dq(F,[.025,.5,.975]); iv[k]=(a-.025,b+.025); row[q,"bias",k]=min(max(m,-3),10)-tx
            a,b=iv["p2.4"]; row[q,"bias","mid"]=(min(b,8)+max(a,-1))/2-tx
            for k,(a,b) in iv.items(): row[q,k]=(a-1e-9<=tx<=b+1e-9,min(b,8)-max(a,-1),max(a-tx,tx-b)>.25)
            row[q,"bias","now"]=min(max(mid,-3),10)-tx
        if tt:
            L=ladder(prof(w,.5)); G={k:dens(prof(w,.5),h) for k,h in HOT.items()}
            for k,(pr,_) in refs.items():
                w2,v2=fitw(pr); P2=prof(w2,.5); L2=ladder(P2)
                for kk,h in HOT.items():
                    x,y=np.clip(dq(G[kk],rng.random(4000)),0,top),np.clip(dq(dens(P2,h),rng.random(4000)),0,top); a,b=np.quantile(x-y,[.0125,.9875]); row[k,kk]="a" if a>0 else "b" if b<0 else None
                row[k,"now"]=pwin2(v,v2,rng); row[k,"99%"]=pwin2(v,v2,rng,.995)
                for c,(_,cc) in CRIT.items(): row[k,c]=pwin(L,L2,cc)
        res.append(row)
    return job[:3],res
CUR=curveset()
if __name__=="__main__":
    T=int(sys.argv[1]); from collections import defaultdict; D=defaultdict(list)
    des=[(5,0),(5,40),(20,0),(100,0)]
    jobs=[(k,*d,T//2,s) for k in CUR for d in des for s in(1,2)]
    with Pool(4) as P:
        for i,(k,res) in enumerate(P.imap_unordered(one,jobs)):
            D[k]+=res
            if i%60==0: print(i,len(jobs),round(time.time()-T0),flush=True); pickle.dump(dict(D),open(sys.argv[2],"wb"))
    pickle.dump(dict(D),open(sys.argv[2],"wb"))
