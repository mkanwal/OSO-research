"""Bias at 50% of the simplest shape-free middle: the closest never-rising rates, read by straight line in log-steps."""
import pickle,sys; sys.path[:0]=["/home/user/oso-research/orchestration-bench"]
import numpy as np
from orchbench import practice as P
W=pickle.load(open("/tmp/claude-0/s/854768145323/scratchpad/laststep/worlds.pkl","rb")); x=np.log2(np.array(P.RUNGS)/3)/np.log2(P.RUNG)
def cross(r):
    if r[0]<.5: return 0.
    for i in range(1,8):
        if r[i]<.5: return x[i-1]+(x[i]-x[i-1])*(r[i-1]-.5)/(r[i-1]-r[i])
    return 7.
rng=np.random.default_rng(4)
for n in (5,10,100):
    out=[]
    for w,cs in W.items():
        for k,v in cs.items():
            c=P.Curve(*v); at,st=c.crossing(.5)
            if st!="on": continue
            t=np.log2(at/3)/np.log2(P.RUNG); e=np.array([cross(P.never_rising(list(rng.binomial(n,c.rungs())/n))) for _ in range(300)])-t
            out.append((e.mean(),e.std(),np.median(e),w[:12]+"/"+k[:12]))
    lim=.2 if n==5 else .15
    print(n,"over the mark:",[(f"{m:+.2f} sd {s:.2f} median {d:+.2f}",k) for m,s,d,k in out if abs(m)>lim],"| hard:",[(f"{m:+.2f}",k[13:]) for m,s,d,k in out if "hard" in k])
