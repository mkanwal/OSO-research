# coverage and false winners, sums equal; own search for the worst pairs
from lib import *
import sys
rng=np.random.default_rng(int(sys.argv[1]) if len(sys.argv)>1 else 5)
KINDS=("trial","n-1","plus1","raw","t")
def stats(p,q,n,M,z=Z):
    a=rng.binomial(n,p,(M,8)); b=rng.binomial(n,q,(M,8)); d=(a-b).sum(1)/n; D=(p-q).sum(); o=[]
    for k in KINDS:
        if k=="t":
            va=(lambda w:(w+.5)*(n-w+.5)/(n+1)**2/n)(np.stack([a,b])); v=va.sum((0,2)); df=v**2/(va**2/(n-1)).sum((0,2))
            zz=z*(1+(z*z+1)/(4*df)); s=np.sqrt(v)*zz      # t quantile, first Cornish-Fisher term
        else: s=z*np.sqrt(se2(a,n,k)+se2(b,n,k))
        # a sure difference with zero error counts as a win for raw
        o.append(((d>s+1e-12).mean(),(d<-s-1e-12).mean(),((d-D)>s+1e-12).mean(),((d-D)<-s-1e-12).mean()))
    return np.array(o)
def tosum(p,S):
    l=np.log(p/(1-p)); lo,hi=-40,40
    for _ in range(60):
        m=(lo+hi)/2; x=1/(1+np.exp(-(l+m))); lo,hi=(m,hi) if x.sum()<S else (lo,m)
    return x
def rand():
    t=rng.integers(4)
    if t==0: p=np.sort(rng.beta(*(rng.choice([.15,.4,1,2],2)),8))[::-1]
    elif t==1: p=logi(rng.choice([.05,.3,1,3,8]),rng.uniform(-1,8))
    elif t==2: # steps
        c=np.sort(rng.integers(0,9,2)); v=np.sort(rng.random(3))[::-1]; p=np.repeat(v,[c[0],c[1]-c[0],8-c[1]])
    else: p=np.full(8,rng.random())
    return np.clip(p,1e-6,1-1e-6)
W=np.array
S=W([.861,.822,.732,.626,.518,.364,.244,.135]); H=W([.818,.776,.722,.672,.651,.624,.6,.399]); ST=W([1,1,1,1,.999,.834,.012,0])
half=W([1,1,1,1,0,0,0,0.])
named={"0.95^n same":(S,S),"flat .5 same":(np.full(8,.5),)*2,"hard to choose same":(H,H),"plain steep same":(ST,ST),
 "all .02 same":(np.full(8,.02),)*2,"all .98 same":(np.full(8,.98),)*2,"all 0 / all 1 same":(np.zeros(8),)*2,"exact step same":(half,half),
 "flat .5 v step 4":(np.full(8,.5),half),"0.95^n v steep same sum":(S,tosum(np.clip(logi(4,3.5),1e-9,1-1e-9),S.sum())),
 "hard to choose v steep":(H,tosum(np.clip(logi(4,3.5),1e-9,1-1e-9),H.sum())),"flat .1 v one rung .8":(np.full(8,.1),W([.8,0,0,0,0,0,0,0])),
 "flat .9 v seven sure + .2":(np.full(8,.9),W([1,1,1,1,1,1,1,.2]))}
for n in (5,10,20,40,100):
    print(f"\n== n={n}  level 0.975: % a wins / b wins / truth outside, for",KINDS)
    for nm,(p,q) in named.items():
        r=100*stats(p,q,n,100_000); print(f"{nm:28}"," | ".join(f"{x[0]:.2f} {x[1]:.2f} {x[2]+x[3]:.2f}" for x in r))
    pairs=[]
    for i in range(500):
        p=rand(); q=p if i%4==0 else tosum(rand(),p.sum()); pairs.append((p,q,stats(p,q,n,4000)))
    for j,k in enumerate(KINDS):
        for side,f in (("two-sided",lambda r:r[j,0]+r[j,1]),("one-sided",lambda r:max(r[j,0],r[j,1]))):
            top=sorted(pairs,key=lambda t:-f(t[2]))[:8]; rr=[(f(stats(p,q,n,60_000)),p,q) for p,q,_ in top]; b=max(rr,key=lambda t:t[0])
            print(f"worst of 500, {k:6} {side}: {100*b[0]:.2f}%", *([f"p={np.round(b[1],2).tolist()} q={np.round(b[2],2).tolist()}"] if n==5 else []))
        print(f"   average two-sided over pairs {100*np.mean([t[2][j,0]+t[2][j,1] for t in pairs]):.2f}%")
