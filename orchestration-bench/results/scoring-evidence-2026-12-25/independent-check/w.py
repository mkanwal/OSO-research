from engine import *; from curves import *
for x in ("negbin p.5 B40","retries q.3","cauchy narrow","best of 3 with cliff","linear in steps","best of 3 slips"):
    p=at(x)(S); rng=np.random.default_rng(3); o=[]
    for n in (200,1000,4000):
        cs=[score.Fit(S,rng.binomial(n,p),[n]*8).crossing(.5) for _ in range(12)]; t=cross(at(x),.5)
        o.append((n,round(np.mean([xpos(c.hi)-xpos(max(c.lo,.01)) for c in cs]),2),sum(c.lo<=t<=c.hi for c in cs)))
    print(x,"(runs, mean width, held of 12)",o)
