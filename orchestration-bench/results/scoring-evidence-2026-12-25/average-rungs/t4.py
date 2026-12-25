# placed extra runs
from lib import *
import sys
from functools import lru_cache
from multiprocessing import Pool
S=np.array([.861,.822,.732,.626,.518,.364,.244,.135]); B3=np.array([.998,.992,.98,.953,.888,.773,.558,.353])
H=np.array([.818,.776,.722,.672,.651,.624,.6,.399]); ST=np.array([1,1,1,1,.999,.834,.012,0]); LO=.9**np.array(R)
fam={"0.95^n":(S,expo(1)),"0.95^n high (bo3)":(B3,None),"0.9^n low":(LO,None),"hard to choose":(H,None),"flat .9":(np.full(8,.9),None),"flat .1":(np.full(8,.1),None),
 "slope1":(logi(1,3.5),logi(1,4.5)),"slope2":(logi(2,3.5),logi(2,4.5)),"slope4":(logi(4,3.5),logi(4,4.5)),"plain steep":(ST,None),"slips single/bo3":(S,B3)}
@lru_cache(None)
def nr(w,n): return score.next_rung(R,w,n)
def by_fit(rng,p,extra,each=5):
    n=np.full(8,each); w=rng.binomial(n,p); batch=max(5,extra//8)
    while extra>0:
        i=nr(tuple(w.tolist()),tuple(n.tolist())); m=min(batch,extra); n[i]+=m; w[i]+=rng.binomial(m,p[i]); extra-=m
    return w,n
def greedy(rng,p,q,extra,M,pooled,each=5,batch=5):
    n=np.full((2,M,8),each); P=np.stack([p,q])[:,None,:]; w=rng.binomial(n,P); I=np.arange(M)
    def gain(w,n): x=(w+.5)/(n+1); v=x*(1-x); return v/n-v/(n+batch)
    for _ in range(extra//batch):
        g=gain(w,n)
        if pooled: g=np.repeat(g.sum(0)[None],2,0)
        for s in (0,1):
            i=(g[s]+1e-9*rng.random((M,8))).argmax(1); n[s,I,i]+=batch; w[s,I,i]+=rng.binomial(batch,P[s,0][i])
    return w,n
def measure(w,n,p,q):
    e=(w/n).sum(-1); d=e[0]-e[1]; D=(p-q).sum(); o=[(e[0]-p.sum()).mean(), d.mean()-D, d.std()]
    for k in ("trial","n-1"):
        s=Z*np.sqrt(se2(w[0],n[0],k)+se2(w[1],n[1],k)); o+=[100*(d>s).mean(),100*(d<-s).mean(),100*(np.abs(d-D)<=s).mean()]
    return o
def slow(a):
    nm,same,extra,seed=a; p,q=fam[nm]; q=p if same else q; rng=np.random.default_rng(seed); x=[]
    for _ in range(200): x.append((by_fit(rng,p,extra),by_fit(rng,q,extra)))
    x=np.array(x); return x[:,:,0].transpose(1,0,2),x[:,:,1].transpose(1,0,2)
if __name__=="__main__":
    print("columns: bias of one setup's sum | bias of difference | sd of difference | trial: %a %b %cover | n-1: %a %b %cover")
    rng=np.random.default_rng(3); M=30000; f=lambda o:" ".join(f"{v:+.3f}" if i<2 else f"{v:.2f}" for i,v in enumerate(o))
    with Pool(1) as P:
        for extra in (40,120):
            t=5+extra//8
            for nm,(p,q) in fam.items():
                for same in ((True,False) if q is not None else (True,)):
                    qq=p if same else q
                    n=np.full((2,M,8),t); print(f"\n[{nm} {'same' if same else 'b better'}] total {t}/rung\n even        ",f(measure(rng.binomial(n,np.stack([p,qq])[:,None,:]),n,p,qq)))
                    print(" own variance",f(measure(*greedy(rng,p,qq,extra,M,False),p,qq))); print(" shared var. ",f(measure(*greedy(rng,p,qq,extra,M,True),p,qq)))
                    if extra==40 and (nm,same) in {("0.95^n",True),("0.95^n high (bo3)",True),("slips single/bo3",False),("slope2",True),("flat .9",True),("0.9^n low",True)}:
                        r=P.map(slow,[(nm,same,extra,s) for s in range(4)]); print(" next_rung   ",f(measure(np.concatenate([x[0] for x in r],1),np.concatenate([x[1] for x in r],1),p,qq)),flush=True)
    print("\noracle placing, runs saved vs even (any n):")
    for nm,(p,q) in fam.items():
        q=p if q is None else q; v=p*(1-p)+q*(1-q); print(nm,f"{100*(1-np.sqrt(v).sum()**2/(8*v.sum())):.0f}%")
