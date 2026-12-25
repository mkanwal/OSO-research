from engine import *; import time
from curves import *
rng=np.random.default_rng(1)
bad=0;t=time.time()
for r in range(60):
    n=[5,20,100][r%3]; ps=[at(x)(S) for x in rng.choice(list(RAW),2)]; res=[];fits=[]
    for p in ps:
        w=rng.binomial(n,p); res.append(study(w,np.full(8,n),{.5:10.,.8:5.})); fits.append(score.Fit(S,w,[n]*8))
    for a,b in zip(res,fits):
        for q,tr in ((.5,10.),(.8,5.)):
            c=b.crossing(q); bad+=(c.lo<=tr<=c.hi)!=(a["g",q]<=score._allowed(.95))
    c=score.compare(*fits,.5,.975); T=score._allowed(.975); u,v=pair(res[0]["g","prof"],res[1]["g","prof"])
    bad+=c.winner!=("a" if u>T else "b" if v>T else None)
print("disagree",bad,time.time()-t)
for x in RAW:
    f=at(x); print(f"{x:34s}",round(cross(f,.5),2),round(cross(f,.8),2),np.round(f(S),2))
