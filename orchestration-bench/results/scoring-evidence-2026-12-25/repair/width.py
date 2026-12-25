import sys,pickle; sys.path[:0]=["/home/user/oso-research/orchestration-bench"]
import numpy as np
from orchbench import practice as P
W=pickle.load(open("/tmp/claude-0/s/854768145323/scratchpad/laststep/worlds.pkl","rb"))
for w,k in (("plain","best_of_3"),("plain","single"),("long conversations tire","manager"),("agents get stuck","single"),("agents get stuck","best_of_3"),("shared blind spots","single"),("slips add up","single"),("slips add up","best_of_3"),("hard to choose","single"),("hard to choose","manager"),("hard to choose","best_of_3"),("exact curves","0.95^steps")):
    p=P.Curve(*W[w][k]).rungs(); s=f"{w[:14]:15}{k:10}"
    for n in (40,100,200,1000,4000):
        c=P.Fit(P.RUNGS,np.round(p*n),[n]*8).crossing(.5); s+=f" {n}: {P.rungs_between(max(c.hi,1),max(c.lo,1)):.2f}"
    print(s)
