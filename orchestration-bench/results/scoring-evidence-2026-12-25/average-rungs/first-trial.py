"""Trial: compare setups by the sum of finish rates over the rungs, instead of the 50% crossing."""
import re, numpy as np
from itertools import combinations
rng=np.random.default_rng(7); N=20000
steps=np.array([3,4,6,9,13,19,28,40.]); L=np.log2(steps); unit=(L[-1]-L[0])/7
def test(p,q,n,z=2.2414):
    a=rng.binomial(n,p,(N,8)); b=rng.binomial(n,q,(N,8))
    d=(a-b).sum(1)/n
    pa=(a+.5)/(n+1); pb=(b+.5)/(n+1)
    se=np.sqrt(((pa*(1-pa)+pb*(1-pb))/n).sum(1))
    return (d>z*se).mean(),(d<-z*se).mean(), (np.abs(d-(p-q).sum())<1.96*se).mean()
def need(p,q):
    for n in range(5,2001):
        if n>100 and n%10: continue
        if max(test(p,q,n)[:2])>=.8: return n
def ex(shift): return .95**(steps*2**(-unit*shift))
def lo(f,shift): x=(L-L[0])/unit; return 1/(1+np.exp(f*(x-3.5-shift)))
print("runs per rung needed, even; gap .5,1,2; and coverage at 5 runs")
for name,f in [("0.95^n",ex)]+[(f"slope {k}",lambda s,k=k:lo(k,s)) for k in (1,2,4)]:
    print(name,[need(f(g/1),f(0)) for g in (.5,1,2)], [round(test(f(1),f(0),n)[2],3) for n in (5,20,100)])
t=open("results/practice-2026-12-24-rescored/summary.md").read(); t=t[t.index("## C."):t.index("## D.")]
worlds={}; w=None
for l in t.splitlines():
    if l.startswith("### "): w=l[4:]
    m=[c.strip() for c in l.strip("|").split("|")]
    if len(m)==12 and re.match(r"^\d[\d.e-]*$",m[4]) and "pick" not in m[0]: worlds.setdefault(w,{})[m[0]]=np.array([float(c) for c in m[4:]])
old={}
for l in t.splitlines():
    m=[c.strip() for c in l.strip("|").split("|")]
    if len(m)>=8 and m[3].endswith("rung") or (len(m)>=8 and "placed" in m[3]): old[m[0],m[1],m[2],m[3]]=m[4:7]
print("\nworld pair | gap crossing | gap in sum | right% now 5,100 | sum test right% 5,10,20,100")
for w,c in worlds.items():
    for a,b in combinations(c,2):
        o=old.get((w,a,b,"5 per rung")) ; o2=old.get((w,a,b,"100 per rung"))
        s=-1 if o is None else 0
        if o is None: a,b=b,a; o=old.get((w,a,b,"5 per rung")); o2=old.get((w,a,b,"100 per rung"))
        d=(c[a]-c[b]).sum(); k=0 if d>0 else 1
        r=[test(c[a],c[b],n) for n in (5,10,20,100)]
        print(f"{w[:22]:22} {a[:8]:8} {b[:9]:9} | {o and o[0]} | {d:+.2f} | {o and o[1]} {o2 and o2[1]} |", *[f"{100*x[k]:.0f}(wrong {100*x[1-k]:.1f}, cov {100*x[2]:.0f})" for x in r])
print("\nidentical setups, false winner:",{w+n:[round(sum(test(p,p,k)[:2])*100,1) for k in (5,10,20,100)] for w,c in worlds.items() for n,p in c.items() if n!="x"})
