# deeper levels (more teams, "firm") at few runs, n-1 error; single-setup interval; and pair-error worst search when matched
from lib import *
from t3lib import *
rng=np.random.default_rng(31); M=400_000
from statistics import NormalDist
for lev in (.95,.975,.99,.998):
    z=NormalDist().inv_cdf((1+lev)/2)
    for n in (5,10,20):
        o=[]
        for p,q in ((np.full(8,.5),)*2,(S0,S0),(H0,H0)):
            a,b=rng.binomial(n,p,(M,8)),rng.binomial(n,q,(M,8)); d=abs((a-b).sum(1)/n)
            o.append([round(100*(d>z*np.sqrt(se2(a,n,k)+se2(b,n,k))).mean(),2) for k in ("trial","n-1")])
        print(f"level {lev} allowed {100*(1-lev):.1f}% n={n} false winner two-sided [trial, n-1]: flat .5 {o[0]}, 0.95^n {o[1]}, hard-to-choose {o[2]}")
z=NormalDist().inv_cdf(.975)
print("one setup's own sum, 95% interval holds truth, n-1 error:")
for nm,p in {"0.95^n":S0,"hard":H0,"flat .5":np.full(8,.5),"flat .95":np.full(8,.95),"slope4":logi(4,3.5),"slope 4 between":logi(4,3.0),"one .8 rest 0/1":np.array([1,1,1,1,1,1,1,.8])}.items():
    print(nm,[(n,round(100*(abs(a.sum(1)/n-p.sum())<=z*np.sqrt(se2(a,n,"n-1"))).mean(),1)) for n in (5,10,20,40) for a in [rng.binomial(n,p,(M,8))]])
