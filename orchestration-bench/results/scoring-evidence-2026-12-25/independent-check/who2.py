import sys; sys.argv=["x"]
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    exec(open("ana.py").read().split("for d in DS:\n  if (d")[0].split("for q in (.5,.8):")[0]+open("ana.py").read()[open("ana.py").read().index("def cum"):].split("for d in DS:\n  if (d")[0])
def marg(A,B,m):   # a wins only if no allowed pair has i<=j+m
    n=min(len(A),len(B));A,B=A[:n],B[:n]; c=cum(A)
    s=np.full(A.shape,-1e9); s[:,:]=np.concatenate([c[:,m:],np.repeat(c[:,-1:],m,1)],1) if m else c
    return -(s+B).max(1)

for d in DS[3:]:
    P=prof[d,"g"]; X=sorted({x for x,_ in P if "jump" not in x})
    S=[]
    for i,x in enumerate(X):
        for y in X[i+1:]:
            z=[pairs(P[x,0],np.roll(P[y,0],h,0)) for h in(0,3,11,23)]; S.append(np.maximum(np.concatenate([a for a,_ in z]),np.concatenate([b for _,b in z])))
    J=[]
    for x in X:
        z=[pairs(P[x,0],np.roll(P["one jump .95 to .3",0],h,0)) for h in(0,3,11,23)]; J.append(np.maximum(np.concatenate([a for a,_ in z]),np.concatenate([b for _,b in z])))
    for F in (1.25,1.1,1.,.9,.8,.7):
        w=[(s>T(F,.975)).mean()*100 for s in S]; v=[(s>T(F,.975)).mean()*100 for s in J]
        c=[np.mean([o["g",.5]<=T(F,.95) for o in cov[k]]) for k in cov if k[2]==d and "one jump .95" not in k[0] and "q.15" not in k[0]]
        pw=[100*np.mean([(pairs(P[x,g],P[x,0])[0]>T(F,.975)).mean() for x in X]) for g in (1.,)]
        print(d,F,"no-jump pairs: mean %.2f max %.1f over3 %d/%d | with jump: max %.1f over3 %d/%d"%(np.mean(w),max(w),sum(np.array(w)>3),len(w),max(v),sum(np.array(v)>3),len(v)),"| cov 39 curves mean %.3f min %.3f"%(np.mean(c),min(c)),"power 1,2 rungs",np.round(pw,1))
