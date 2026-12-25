from engine import *; from curves import *
rng=np.random.default_rng(777)
for x,y,n in (("ceiling .8 cauchy","one jump .95 to .3",100),("ceiling .8 cauchy","one jump .95 to .3",20)):
    p,q=at(x,10.)(S),at(y,10.)(S); print(x,y,np.round(p,3),np.round(q,3))
    r=[score.compare(score.Fit(S,rng.binomial(n,p),[n]*8),score.Fit(S,rng.binomial(n,q),[n]*8),.5,.975) for _ in range(300)]
    print("winners",{k:sum(c.winner==k for c in r) for k in("a","b",None)},"of 300; example",next((c for c in r if c.winner),None))
