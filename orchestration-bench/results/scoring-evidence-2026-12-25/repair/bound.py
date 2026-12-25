"""Two-curve (Hammersley-Chapman-Robbins) bound. An estimate of the 50% crossing whose bias is within b on a world's curve AND on
one look-alike has, on the world's curve, a spread of at least (gap - 2b) / sqrt(chi2). chi2 of all runs; for placed runs the
largest it can be wherever the 40 go. Look-alikes: the new set of curves with their crossing on the ladder."""
import sys, pickle; sys.path[:0]=[".","/home/user/oso-research/orchestration-bench"]
import numpy as np, sceptic as SC
from math import log2
S=(3,4,6,9,13,19,28,40); un=log2(40/3)/7; W=pickle.load(open("worlds.pkl","rb"))
_,_,_,_,_,p,*_=SC._curves(S); at=SC._crossings(S,.5)[0]; p=np.clip(p.astype(float),.001,.999); on=(at>=0)&(at<=7)
def cross(s,r):
    for i in range(1,len(s)):
        if r[i]<.5: return s[i-1]+(s[i]-s[i-1])*(r[i-1]-.5)/(r[i-1]-r[i])
for w,c in (("hard to choose","single"),("hard to choose","manager"),("hard to choose","best_of_3"),("slips add up","best_of_3")):
    s,r=W[w][c]; a=log2(cross(s,r)/3)/un; r=np.clip(np.array([r[s.index(n)] for n in S]),.001,.999)
    L=np.log1p((p-r[:,None])**2/(r*(1-r))[:,None])
    for name,b,x in (("5",.2,5*L.sum(0)),("5+40",.15,5*L.sum(0)+40*L.max(0)),("100",.15,100*L.sum(0))):
        sd=np.where(on,(np.abs(at-a)-2*b)/np.sqrt(np.expm1(np.minimum(x,60))),0); i=sd.argmax()
        print(f"{c:<10}{name:<5} crossing {a:.2f}: spread at least {sd[i]:.2f} | look-alike crosses at {at[i]:.2f} rungs ({3*2**(un*at[i]):.1f} steps):",(p[:,i]).round(2),"world",r.round(2) if name=="5" else "")
