import os; os.environ["OPENBLAS_NUM_THREADS"]="1"
import sys; sys.path.insert(0,"/home/user/oso-research/orchestration-bench")
import numpy as np
from orchbench import practice as P, score as M
rng=np.random.default_rng(5)
for name in list(P.SLOPES)[:2]:
    c=P.SLOPES[name]
    for gap in (.5,1):
        a=np.array([c(s/P.RUNG**(gap/2)) for s in P.RUNGS]); b=np.array([c(s*P.RUNG**(gap/2)) for s in P.RUNGS])
        for n in (100,200,400,1000):
            w=[M.compare(*(M.Fit(P.RUNGS,rng.binomial(n,p),[n]*8) for p in (a,b)),.5,.975).winner for _ in range(300)]
            print(name,gap,n,{k:round(w.count(k)/3) for k in set(w)},flush=True)
