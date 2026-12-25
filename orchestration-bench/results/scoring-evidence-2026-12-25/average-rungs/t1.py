# 1a: the trial itself, by exact enumeration-free big Monte Carlo of my own; variants of the error
from lib import *
rng=np.random.default_rng(11); M=100_000
def sim(p,q,n,kinds=("trial","n-1"),z=Z):
    a=rng.binomial(n,p,(M,8)); b=rng.binomial(n,q,(M,8)); d=(a-b).sum(1)/n; D=(p-q).sum()
    out={}
    for k in kinds:
        s=np.sqrt(se2(a,n,k)+se2(b,n,k)); out[k]=((d>z*s).mean(),(d<-z*s).mean(),(np.abs(d-D)<=z*s).mean())
    return out
def need(p,q,kind="n-1",cap=3000):
    s=1 if (p-q).sum()>0 else 0; lo,hi=3,4
    ok=lambda n: sim(p,q,n,(kind,))[kind][1-s]>=.8
    while not ok(hi):
        lo,hi=hi,hi*2
        if hi>cap: return None
    while hi-lo>1:
        m=(lo+hi)//2
        if ok(m): hi=m
        else: lo=m
    return hi
fam=[("0.95^n",lambda s,c=0:expo(s))]+[(f"slope {k}",lambda s,c=3.5,k=k:logi(k,c+s)) for k in(1,2,4)]
print("shift 1 rung: sum gap; needed runs per rung (.5,1,2) trial error / n-1 error")
for nm,f in fam:
    print(nm,[round((f(g)-f(0)).sum(),2) for g in(.5,1,2)],[need(f(g),f(0),"trial") for g in(.5,1,2)],[need(f(g),f(0)) for g in(.5,1,2)])
for k in (1,2,4):
    print("slope",k,"phases of centre 3.0,3.25,3.5,3.75, need n-1:",[[need(logi(k,c+g),logi(k,c)) for g in(.5,1,2)] for c in(3,3.25,3.5,3.75)])
S=np.array([.861,.822,.732,.626,.518,.364,.244,.135]); B=np.array([.998,.992,.98,.953,.888,.773,.558,.353])
for n in (5,10,20,100): print("slips single v bo3",n,{k:np.round(v,4).tolist() for k,v in sim(B,S,n,("trial","n-1")).items()})
