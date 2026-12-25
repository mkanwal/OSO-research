"""Least spread of any estimate whose bias is within b on a world's curve and on a few look-alikes crossing 50% on the ladder;
beside it bias and spread of the final fit. sd >= (|c.(th - a)| - b (|c|_1 + |sum c|)) / sqrt(c G c) for every c."""
import sys, pickle, math; sys.path[:0]=[".","/home/user/oso-research/orchestration-bench"]
import numpy as np, final200 as F
from orchbench import practice as P
from multiprocessing import Pool
P.score=F; P.Fit=F.Fit
S=P.RUNGS; UN=math.log2(40/3)/7; W=pickle.load(open("worlds.pkl","rb"))
at=F._crossings(S,.5)[0]; p=np.clip(F._curves(S)[5].astype(float),.001,.999).T; on=(at>=0)&(at<=7)
def least(Q,th,a,r,n,b):
    l=(Q-r)/np.sqrt(r*(1-r)); G=np.exp(n*np.log1p(np.einsum("ik,jk->ijk",l,l)).sum(2))-1; d=th-a
    I=np.linalg.inv(G+1e-4*np.diag(np.diag(G))); L=np.linalg.eigvalsh(I).max()*(len(th)+1); o=np.zeros(len(th)); b0=best=0.
    for i in range(400):
        c=I@(d+o-b0)
        if i%100==99 or i==0: best=max(best,(abs(c@d)-b*(np.abs(c).sum()+abs(c.sum())))/math.sqrt(c@G@c+1e-30))
        o=np.clip(o-c/L,-b,b); b0=float(np.clip(b0+c.sum()/L,-b,b))
    return best
def one(job):
    c,n,b,each,extra=job; curve=P.Curve(*W["hard to choose"][c]); r=np.clip(curve.rungs(),.002,.998); a=math.log2(curve.crossing(.5)[0]/3)/UN; rng=np.random.default_rng(1)
    chi=np.exp(np.minimum(n*np.log1p((p-r)**2/(r*(1-r))).sum(1),50))-1; near=np.flatnonzero((chi<3)&on); best,ch=0,[]
    for _ in range(5):
        t=rng.choice(near,40); s=[least(p[ch+[k]],at[ch+[k]],a,r,n,b) for k in t]; j=int(np.argmax(s))
        if s[j]<=best*1.01: break
        best=s[j]; ch.append(int(t[j]))
    e=np.array([math.log2(min(max(P.observe(curve.rungs(),each,extra,rng).crossing(.5).steps,1),120)/3)/UN for _ in range(400)])-a
    return f"{c:<10}{each}+{extra}: any estimate within {b} there and on {len(ch)} look-alikes ({n} per rung) has spread >= {best:.2f} rungs | final fit: bias {e.mean():+.2f}, spread {e.std():.2f}"
if __name__=="__main__":
    with Pool(4) as q:
        for x in q.imap(one,[(c,n,b,e,x) for c in ("single","manager","best_of_3") for n,b,e,x in ((5,.2,5,0),(10,.15,5,40),(100,.15,100,0))]): print(x,flush=True)
