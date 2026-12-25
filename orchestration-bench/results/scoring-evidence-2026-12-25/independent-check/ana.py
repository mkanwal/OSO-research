import pickle,glob,sys; import numpy as np
from collections import defaultdict
from statistics import NormalDist
def load(p):
    r={}
    for f in glob.glob(p+"?.pkl"): r.update(pickle.load(open(f,"rb")))
    return r
T=lambda F,l:F*NormalDist().inv_cdf((1+l)/2)**2/2
FS=(.6,.8,1,1.1,1.25); DS=((5,0),(20,0),(100,0),(5,40))
cov={**load("cover"),**{k:v for k,v in load("placed").items()}}
for q in (.5,.8):
  for d in DS:
    ks=[k for k in cov if k[2]==d and ("g",q) in cov[k][0]]
    if not ks: continue
    print(f"\nq{q} design {d}, {len(ks)} curves, {len(cov[ks[0]])} reps")
    for g in "gu":
        for F in FS:
            c=np.array([np.mean([o[g,q]<=T(F,.95) for o in cov[k]]) for k in ks]); o=np.argsort(c)
            print(" guard" if g=="g" else " no guard",F,f"mean {c.mean():.3f} min {c.min():.3f} <90%: {(c<.9).sum()} <93%: {(c<.93).sum()}",[(ks[i][0],round(c[i],3)) for i in o[:3]] if F in (.8,1,1.25) else "")
    if q==.5:
        a=[o for k in ks for o in cov[k]]
        print(" mean 1/f",np.mean([1/o["f"] for o in a]).round(3),"share f<1",np.mean([o["f"]<1 for o in a]).round(3),"mean k",np.mean([o["k"] for o in a]).round(3),"share k<1",np.mean([o["k"]<1 for o in a]).round(3))
        print(" width on ladder",{(g,F):round(float(np.mean([o[g,"w",F] for o in a])),2) for g in "gu" for F in (.8,1,1.25)})
        b={k[0]:np.mean([o["mid"] for o in cov[k]]) for k in ks}; print(" bias worst",sorted(((round(v,2),k) for k,v in b.items()),key=lambda x:-abs(x[0]))[:4])
def cum(A): return np.maximum.accumulate(A,1)
def pairs(A,B):
    n=min(len(A),len(B)); A,B=A[:n],B[:n]
    return -(cum(A)+B).max(1),-(cum(B)+A).max(1)
U=(np.log2(40)-np.log2(3))/7
pp={**load("pairs"),**{k:v for k,v in load("placed").items() if k[1] is not None}}
prof=defaultdict(dict)
for (x,w,d),v in pp.items():
    gap=round(float(np.log2(w/10)/U),2)
    for g in "gu": prof[d,g][x,gap]=np.array([o[g,"prof"] for o in v])
for d in DS:
  if (d,"g") not in prof: continue
  print("\nPAIRS",d,"level .975")
  for g in "gu":
    P=prof[d,g]; X=sorted({x for x,_ in P}); G=sorted({y for _,y in P})
    S={}
    def add(key,A,B,shifts):
        s=[pairs(A,np.roll(B,h,0)) for h in shifts]; S.setdefault(key,[]).append((np.concatenate([a for a,_ in s]),np.concatenate([b for _,b in s])))
    for i,x in enumerate(X):
        if (x,0) in P: add("same0",P[x,0],P[x,0],(1,7,19))
        for y in X[i+1:]:
            if (x,0) in P and (y,0) in P: add("unlike0",P[x,0],P[y,0],(0,3,11,23))
        for G1 in G[1:]:
            if (x,G1) in P and (x,0) in P: add(("same",G1),P[x,G1],P[x,0],(0,3,11))
            for y in X:
                if y!=x and (x,G1) in P and (y,0) in P: add(("unlike",G1),P[x,G1],P[y,0],(0,3))
    for F in FS:
        t=T(F,.975); line=[]
        for key,v in S.items():
            a=np.array([(s>t).mean() for s,_ in v]); b=np.array([(s>t).mean() for _,s in v])
            if key in("same0","unlike0"): line.append(f"{key}: any mean {100*(a+b).mean():.2f}% max {100*(a+b).max():.1f}% >3%:{(a+b>.03).sum()}/{len(a)}")
            else: line.append(f"{key[0]}{key[1]}: right {100*a.mean():.1f}% wrong max {100*b.max():.1f}%")
        print(" guard" if g=="g" else " noguard",F,"| ".join(line))
    if g=="g": print("  per-shape power gap1, F=1.25/1/.8:",{x:[int(round(100*(pairs(P[x,1.0],P[x,0])[0]>T(F,.975)).mean())) for F in (1.25,1,.8)] for x in X if (x,1.0) in P})
