"""Held-out curves drawn at random; made before the choice of the final method, run once after it."""
import numpy as np
from curves import S,U,r,truth
def smooth(kind,z): return {"l":1/(1+np.exp(np.clip(z,-60,60))),"g":np.exp(-np.log(2)*np.exp(np.minimum(z,50))),"p":.5**(np.exp2(np.minimum(z*U*.8,20)))}[kind]
def draw(rng):
    if rng.random()<.35:                                  # any falling staircase through the rungs, straight between them
        p=np.sort(rng.random(8)*rng.dirichlet([1,1])[0]*0+np.cumsum(rng.dirichlet(np.full(9,.5)))[:8])[::-1].copy()
        return "random steps",lambda n:np.interp(r(n,3),r(S,3),p)
    k=rng.integers(1,4); w=rng.dirichlet(np.ones(k)); top=1-rng.choice([0,rng.random()*.3])
    parts=[(w[i],float(np.exp(rng.uniform(np.log(3),np.log(45)))),float(np.exp(rng.uniform(np.log(.7),np.log(10)))),str(rng.choice(list("lgp")))) for i in range(k)]
    return f"{k} drops",lambda n:top*sum(a*smooth(kind,s*r(n,at)) for a,at,s,kind in parts)
def curves(n,seed):
    rng=np.random.default_rng(seed); out={}
    while len(out)<n:
        kind,f=draw(rng)
        if truth(f,.5)[1]=="on": out[f"F{len(out)} {kind}"]=f
    return out
if __name__=="__main__":
    for k,f in curves(40,20261225).items(): print(k,np.round(f(S),2),truth(f,.5)[0])
