from lib import *
rng=np.random.default_rng(9)
g,w=np.polynomial.hermite_e.hermegauss(60); w=w/w.sum()
def cond(p,s):          # a with E[logistic(a+s u)]=p
    lo,hi=np.full(8,-60.),np.full(8,60.)
    for _ in range(60):
        m=(lo+hi)/2; v=(1/(1+np.exp(-(m[:,None]+s*g))))@w; up=v<p; lo,hi=np.where(up,m,lo),np.where(up,hi,m)
    return lo
L=lambda x:1/(1+np.exp(-x))
def icc(s):
    a=cond(np.full(8,.5),s)[0]; q=L(a+s*g); return ((q**2)@w-.25)/.25
print("same-task correlation at p=.5 for spread 0,1,2,3:",[round(icc(s),2) for s in (0,1,2,3)])
def draw(p,q,s,M,tasks,reps,matched):
    a,b=cond(p,s),cond(q,s); u=rng.standard_normal((M,8,tasks)); v=u if matched else rng.standard_normal((M,8,tasks))
    return rng.binomial(reps,L(a[:,None]+s*u)),rng.binomial(reps,L(b[:,None]+s*v))
def rep(d,D,v):
    s=Z*np.sqrt(v); return f"a {100*(d>s).mean():5.1f} b {100*(d<-s).mean():5.2f} held {100*(np.abs(d-D)<=s).mean():.1f}"
def errors(A,B,reps):
    """A,B: wins per task. naive binomial; by task (unpaired); paired by task."""
    M,_,t=A.shape; n=t*reps; a,b=A.sum(2),B.sum(2); d=(a-b).sum(1)/n
    o={"runs as independent":se2(a,n,"n-1")+se2(b,n,"n-1")}
    if t>1:
        cov=((A/reps*B/reps).mean(2)-a/n*b/n)/(t-1)      # covariance of the two rung means
        o["same, less 2 x covariance"]=np.maximum(o["runs as independent"]-2*cov.sum(1),.25*o["runs as independent"]) if reps==1 else None
        if reps==1:
            disc=(A!=B).sum(2); net=(A.astype(int)-B).sum(2)
            o["paired, +1 split pair"]=(((disc+1)/(n+1))-(net/(n+1))**2).sum(1)/(n-1)
            o["paired, +.5 split pair"]=(((disc+.5)/(n+.5))-(net/(n+.5))**2).sum(1)/(n-1)
        else:
            va=((A/reps).var(2,ddof=1)+(B/reps).var(2,ddof=1))/t; o["by task"]=va.sum(1)
            o["by task, paired"]=((A-B)/reps).var(2,ddof=1).sum(1)/t
    return d,o
S=expo(0); f={"0.95^n one rung":(expo(1),S),"0.95^n same":(S,S),"slope 2 one rung":(logi(2,4.5),logi(2,3.5)),"slope 2 same":(logi(2,3.5),)*2,"flat .5 same":(np.full(8,.5),)*2}
M=20000
for nm,(p,q) in f.items():
    D=(p-q).sum()
    for n in (5,10,20,40):
        for s in (0,1,2):
            for matched in (False,True):
                if not matched and s: continue
                d,o=errors(*draw(p,q,s,M,n,1,matched),1); print(f"{nm:17} n={n:3} spread {s} {'matched' if matched else 'own    '} sd {d.std():.3f} |",*[f"{k}: {rep(d,D,v)} |" for k,v in o.items() if v is not None and (matched or k=='runs as independent')],flush=True)
print("\n-- repeats on the same tasks, 20 runs per rung = 4 tasks x 5 or 10 x 2; 40 = 8 x 5")
for nm in ("0.95^n same","flat .5 same","0.95^n one rung"):
    p,q=f[nm]; D=(p-q).sum()
    for t,k in ((20,1),(10,2),(4,5),(8,5)):
        for s in (1,2):
            for matched in (False,True):
                d,o=errors(*draw(p,q,s,8000,t,k,matched),k); print(f"{nm:16} {t}x{k} spread {s} {'matched' if matched else 'own    '} sd {d.std():.3f} |",*[f"{a}: {rep(d,D,v)} |" for a,v in o.items() if v is not None and (matched or "pair" not in a and "cov" not in a)],flush=True)
