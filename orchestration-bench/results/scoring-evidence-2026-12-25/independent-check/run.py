import sys; from engine import *; from curves import *
import pickle,time,zlib
SHAPES=["lomax 1","negbin p.5 B40","retries q.3","linear in log","cauchy narrow","cauchy wide","ceiling .6 sharp","ceiling .8 cauchy",
 "one jump .95 to .3","two kinds, easy and hard","best of 3 with cliff","staircase A"]
def place(p,each,extra,rng):
    r=np.full(8,each); w=rng.binomial(r,p)
    for _ in range(extra//5):
        i=score.next_rung(S,w,r); r[i]+=5; w[i]+=rng.binomial(5,p[i])
    return w,r
which,part=sys.argv[1],int(sys.argv[2])
if which=="cover": jobs=[(x,None,d,300) for d in ((5,0),(20,0),(100,0)) for x in RAW]
if which=="pairs": jobs=[(x,10*2**(UNIT*g),d,200) for d in ((5,0),(20,0),(100,0)) for x in SHAPES for g in (0,.25,1,2)]
if which=="placed": jobs=[(x,10*2**(UNIT*g),(5,40),100) for x in SHAPES for g in (0,1)]
if which=="placed" and part==9: jobs=jobs[:1]
t=time.time(); res={}
for n,(x,w,d,R) in enumerate(jobs):
    if n%2!=part%2: continue
    f=at(x,w); p=f(S); tr={q:cross(f,q) for q in (.5,.8)}; tr={q:v for q,v in tr.items() if 3<=v<=40}
    rng=np.random.default_rng(zlib.crc32(repr((x,w,d)).encode())); out=[]
    for _ in range(R):
        a,b=place(p,*d,rng); o=study(a,b,tr)
        if w is None or 0: o.pop(("g","prof"),0);o.pop(("u","prof"),0)
        else: o={k:(v.astype(np.float32) if isinstance(v,np.ndarray) else v) for k,v in o.items()}
        out.append(o)
    res[x,w,d]=out
    print(n,len(jobs),x,w,d,round(time.time()-t),flush=True)
    pickle.dump(res,open(f"{which}{part}.pkl.tmp","wb")); os.replace(f"{which}{part}.pkl.tmp",f"{which}{part}.pkl")
