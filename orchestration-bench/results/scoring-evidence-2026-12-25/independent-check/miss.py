from engine import *; from curves import *
# how far the 95% interval misses, in rungs, and raw-score alternatives
for x,n in (("one jump .95 to .3",20),("whole retries q.15",20),("one jump .95 to .3",100),("whole retries q.15",100),("negbin p.5 B40",20)):
    f=at(x);p=f(S);t=xpos(cross(f,.5)); rng=np.random.default_rng(5); m=[];side=[];ex=[]
    for _ in range(120):
        w=rng.binomial(n,p); c=score.Fit(S,w,[n]*8).crossing(.5); l,h=xpos(max(c.lo,.01)),xpos(max(c.hi,.01)); e=max(l-t,t-h,0)
        if e: m.append(e);side.append(l>t);ex.append((w.tolist(),round(c.lo,1),round(c.hi,1)))
    print(x,n,"truth",round(cross(f,.5),2),"missed",len(m)/120,"by median",np.round(np.median(m) if m else 0,2),"max",np.round(max(m,default=0),2),"above truth",np.mean(side) if m else "",ex[:2])
# claims: narrow no further beyond ~200
for x in ("negbin p.5 B40","best of 3 slips","nearly flat .58 to .42"):
    p=at(x)(S); print(x,[(n,round(xpos(c.hi)-xpos(max(c.lo,.01)),2)) for n in (100,200,1000,4000) for c in [score.Fit(S,np.round(p*n),[n]*8).crossing(.5)]])
