import sys; sys.argv=["x"]
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    exec(open("ana.py").read().split("for d in DS:\n  if (d")[0].split("for q in (.5,.8):")[0]+open("ana.py").read()[open("ana.py").read().index("def cum"):].split("for d in DS:\n  if (d")[0])
def marg(A,B,m):   # a wins only if no allowed pair has i<=j+m
    n=min(len(A),len(B));A,B=A[:n],B[:n]; c=cum(A)
    s=np.full(A.shape,-1e9); s[:,:]=np.concatenate([c[:,m:],np.repeat(c[:,-1:],m,1)],1) if m else c
    return -(s+B).max(1)
for d in DS[:3]:
    P=prof[d,"g"]; X=sorted({x for x,_ in P})
    for F in (1.25,1.):
        t=T(F,.975); r=[]
        for i,x in enumerate(X):
            for y in X[i+1:]:
                a=np.concatenate([pairs(P[x,0],np.roll(P[y,0],h,0))[0] for h in(0,3,11,23)]);b=np.concatenate([pairs(P[x,0],np.roll(P[y,0],h,0))[1] for h in(0,3,11,23)])
                r.append((round(100*((a>t)|(b>t)).mean(),1),x,y))
        print(d,F,sorted(r)[::-1][:4])
        for m in (0,5,10):
            w=[max((marg(P[x,0],np.roll(P[y,0],h,0),m)>t).mean()for h in (0,)) for x in X for y in X if x!=y]
            pw=[np.mean([(marg(P[x,g],P[x,0],m)>t).mean() for x in X if (x,g) in P]) for g in (1.,2.)]
            print("   margin cells",m,"one-sided wrong max",round(100*max(w),1),"power gap1,gap2",np.round(100*np.array(pw),1))
