import numpy as np
S=np.array([3,4,6,9,13,19,28,40]); U=np.log2(40/3)/7
r=lambda a,b: np.log2(np.asarray(a,float)/b)/U
def drop(n,at,k): return 1/(1+np.exp(np.clip(k*r(n,at),-60,60)))        # k = log-odds per rung
def drops(*parts): return lambda n: 1-sum(w*(1-drop(n,at,k)) for w,at,k in parts)
def via(ps):                                                       # logit-linear between the rungs
    ps=np.array(ps); L=np.log(ps/(1-ps)); X=r(S,3)
    return lambda n: 1/(1+np.exp(-np.interp(r(n,3),X,L)))
def gomp(n,at,k): return np.exp(-np.log(2)*np.exp(np.minimum(k*r(n,at),50)))
off=np.random.default_rng(77).normal(0,.5,8); off2=np.random.default_rng(78).normal(0,.5,8)
def jit(f,o): p=np.clip(f(S),.002,.998); L=np.log(p/(1-p))+o; return via(1/(1+np.exp(-L)))
C={
# plateau then cliff: height .92/.8/.7/.6/.56, cliff in several places (loss done by rung 1-3)
"plateau .92, cliff 24": lambda n:(1-.08*(1-np.exp(-n/3)))*drop(n,24,6),
"plateau .80, cliff 12": lambda n:(1-.20*(1-np.exp(-n/2)))*drop(n,12,5),
"plateau .75, cliff 33": lambda n:(1-.25*(1-np.exp(-n/4)))*drop(n,33,5),
"plateau .65, cliff 16": lambda n:(1-.35*(1-np.exp(-n/2)))*drop(n,16,5),
"plateau .58, cliff 26": lambda n:(1-.42*(1-np.exp(-n/3)))*drop(n,26,5),
"plateau .55, cliff 10": lambda n:(1-.45*(1-np.exp(-n/2)))*drop(n,10,6),
"plateau .45, cliff 30": lambda n:(1-.55*(1-np.exp(-n/5)))*drop(n,30,6),
"plateau .40 late loss, cliff 34": lambda n:(1-.6*(1-np.exp(-(n/8.)**2)))*drop(n,34,6),
# two or three drops (a mix of easy and hard tasks)
"two drops 30% at 6, rest at 22": drops((.3,6,5),(.7,22,5)),
"two drops 42% at 7, rest at 27": drops((.42,7,5),(.58,27,5)),
"two drops 58% at 7, rest at 27": drops((.58,7,5),(.42,27,5)),
"two drops 25% at 16, rest at 34": drops((.25,16,6),(.75,34,6)),
"three drops 5/13/30": drops((.3,5,5),(.35,13,5),(.35,30,5)),
# steep
"step at 16 (between rungs)": lambda n:np.where(np.asarray(n)<16,.995,.005),
"steep 12 per rung at 13 (on a rung)": lambda n:drop(n,13,12),
"steep 8 at 7, 3% slips": lambda n:.97*drop(n,7,8),
"step at 34": lambda n:np.where(np.asarray(n)<34,.98,.01),
# shallow
"0.97^n": lambda n:.97**np.asarray(n,float),
"0.98^n, cliff 38": lambda n:.98**np.asarray(n,float)*drop(n,38,6),
"even .5 per rung at 11": lambda n:drop(n,11,.5),
"even .35 per rung at 14": lambda n:drop(n,14,.35),
"0.94^n, cliff 15": lambda n:.94**np.asarray(n,float)*drop(n,15,5),
"30% failure, 1 per rung at 20": lambda n:.7*drop(n,20,1),
"1-(n/45)^2": lambda n:np.clip(1-(np.asarray(n)/45.)**2,0,1),
"compounding to a floor of .15": lambda n:.15+.85*.88**np.asarray(n,float),
# never at 50%, always passing, flat
"never 50%: .42, cliff 25": lambda n:.42*drop(n,25,5),
"never 50%: .3 falling": lambda n:.35*.97**np.asarray(n,float),
"always .98": lambda n:np.full(np.shape(n),.98),
"flat .85": lambda n:np.full(np.shape(n),.85),
"flat .60": lambda n:np.full(np.shape(n),.60),
"flat .42": lambda n:np.full(np.shape(n),.42),
# bumps and uneven rungs
"bump up at 13": via([.97,.93,.85,.68,.80,.45,.15,.03]),
"dip at 6, recovers": via([.95,.9,.66,.84,.75,.55,.2,.04]),
"dip under 50% at 9": via([.9,.85,.7,.42,.62,.5,.25,.08]),
"uneven rungs on 2 per rung at 14": jit(lambda n:drop(n,14,2),off),
"uneven rungs on 0.95^n": jit(lambda n:.95**np.asarray(n,float),off2),
}
# all cross 50% at 11 exactly, or 21: true gap 0, unlike shapes
def scaled(f):    # move along the ladder so that 50% falls at `at`
    return f
def at(f,to):
    g=np.geomspace(.2,2000,400001); c=g[np.argmax(f(g)<.5)]
    return lambda n: f(np.asarray(n,float)*c/to)
for to in (11,21):
    C|={f"@{to} step":lambda n,to=to:np.where(np.asarray(n)<to,.99,.01),
        f"@{to} even 2":lambda n,to=to:drop(n,to,2),
        f"@{to} p^n":lambda n,to=to:.5**(np.asarray(n,float)/to),
        f"@{to} plateau .6":at(C["plateau .58, cliff 26"],to),
        f"@{to} two drops":at(C["two drops 30% at 6, rest at 22"],to),
        f"@{to} early drop, long tail":at(C["two drops 58% at 7, rest at 27"],to)}
def fallen(p):    # nearest never-rising curve
    out=[]
    for v in p:
        out.append([v,1])
        while len(out)>1 and out[-2][0]<out[-1][0]:
            b=out.pop();a=out.pop();out.append([(a[0]*a[1]+b[0]*b[1])/(a[1]+b[1]),a[1]+b[1]])
    return np.concatenate([np.full(c,v) for v,c in out])
def truth(f,q):
    g=np.geomspace(3,40,20001); p=fallen(np.asarray(f(g),float))
    if p[0]<q: return None,"below"
    if p[-1]>=q: return None,"above"
    return float(g[np.argmax(p<q)]),"on"
T={k:{q:truth(f,q) for q in(.5,.8)} for k,f in C.items()}
def gap(a,b): return float(r(T[a][.5][0],T[b][.5][0]))
_n=[k for k in C if T[k][.5][1]=="on"]
PAIRS=[(a,b) for i,a in enumerate(_n) for b in _n[i+1:] if (a[:3]==b[:3] if a[0]=="@"==b[0] else a[0]!="@"!=b[0] and abs(gap(a,b))<1.0)]
if __name__=="__main__":
    for k,f in C.items(): print(f"{k:36s}",np.round(f(S),2),*[truth(f,q) for q in(.5,.8)])
    print(len(PAIRS)); print(*[(a,b,round(gap(a,b),2)) for a,b in PAIRS if a[0]!="@"],sep="\n")
