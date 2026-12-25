# error from rungs pooled where the rates tie or rise ("harder is never easier")
from lib import *
def se2pool(w,n,den=0):
    """w: M x 8, same n on each rung"""
    c=np.concatenate([np.zeros((len(w),1)),np.cumsum(w,1)],1); av=np.full((len(w),8,8),np.nan)
    for k in range(8):
        for j in range(k,8): av[:,k,j]=(c[:,j+1]-c[:,k])/((j-k+1)*n)
    iso=np.stack([np.nanmin(np.stack([np.nanmax(av[:,k,i:],1) for k in range(i+1)],1),1) for i in range(8)],1)
    m=(np.abs(iso[:,:,None]-iso[:,None,:])<1e-9).sum(2)*n
    p=(iso*m+.5)/(m+1); return (p*(1-p)/(n-den)).sum(1)
exec(open("t3.py").read().split("KINDS=")[1].split("def stats")[0].join(["KINDS=",""])) if 0 else None
src=open("t3.py").read(); src=src[src.index("def tosum"):src.index("for n in (5,10")]
rng=np.random.default_rng(77); exec(src)
KINDS=("trial","n-1","pool","pool n-1")
def stats(p,q,n,M,z=Z):
    a=rng.binomial(n,p,(M,8)); b=rng.binomial(n,q,(M,8)); d=(a-b).sum(1)/n; D=(p-q).sum(); o=[]
    for v in (se2(a,n)+se2(b,n),se2(a,n,"n-1")+se2(b,n,"n-1"),se2pool(a,n)+se2pool(b,n),se2pool(a,n,1)+se2pool(b,n,1)):
        s=z*np.sqrt(v)+1e-12; o.append(((d>s).mean(),(d<-s).mean(),((d-D)>s).mean(),((d-D)<-s).mean()))
    return np.array(o)
UN=W([.97,.93,.85,.68,.80,.45,.15,.03]); named["uneven, a rung too easy, same"]=(UN,UN); named["exact .95^n v uneven"]=(S,tosum(UN,S.sum())); named["one rung lost (1,1,0,1,1,0,0,0) .1 noise"]=(W([.95,.95,.1,.95,.95,.05,.05,.05]),)*2
if __name__=="__main__":
    for n in (5,10,20,100):
        print(f"\n== n={n} % a/b/outside for",KINDS)
        for nm,(p,q) in named.items():
            r=100*stats(p,q,n,40_000); print(f"{nm:40}"," | ".join(f"{x[0]:.2f} {x[1]:.2f} {x[2]+x[3]:.2f}" for x in r))
        pairs=[]
        for i in range(400):
            p=rand(); q=p if i%4==0 else tosum(rand(),p.sum()); pairs.append((p,q,stats(p,q,n,4000)))
        for j,k in enumerate(KINDS):
            for side,f in (("two-sided",lambda r:r[j,0]+r[j,1]),("one-sided",lambda r:max(r[j,0],r[j,1]))):
                top=sorted(pairs,key=lambda t:-f(t[2]))[:8]; rr=[(f(stats(p,q,n,40_000)),p,q) for p,q,_ in top]; b=max(rr,key=lambda t:t[0])
                print(f"worst of 400, {k:8} {side}: {100*b[0]:.2f}%", *([f"p={np.round(b[1],2).tolist()} q={np.round(b[2],2).tolist()}"] if n==5 else []),flush=True)
    print("\npower, one rung better: % right for",KINDS)
    for nm,f in [("0.95^n",lambda s:expo(s))]+[(f"slope {k}",lambda s,k=k:logi(k,3.5+s)) for k in(1,2,4)]+[("slips",lambda s:W([.998,.992,.98,.953,.888,.773,.558,.353]) if s else S)]:
        for n in (5,10,20,40): r=stats(f(1),f(0),n,40_000); print(nm,n,np.round(100*r[:,0],1).tolist(),flush=True)
    print("needed",{})
    for nm,f in [("0.95^n",lambda s:expo(s))]+[(f"slope {k}",lambda s,k=k:logi(k,3.5+s)) for k in(1,2,4)]:
        row=[]
        for g in(.5,1,2):
            lo,hi=2,300
            while hi-lo>1:
                m=(lo+hi)//2
                if stats(f(g),f(0),m,20000)[3,0]>=.8: hi=m
                else: lo=m
            row.append(hi)
        print(nm,"pool n-1 needs",row,flush=True)
