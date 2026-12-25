from engine import *; import sys
sys.path.insert(0,"/home/user/oso-research/orchestration-bench/tests"); import test_score as ts
part=int(sys.argv[1]); al=score._allowed(.95)/1.25
C={**{k:(ts.true_crossing(f,.5),f) for k,f in ts.HOSTILE.items()},**ts.UNEVEN}
for n in (5,20,100):
    for i,(k,(t,f)) in enumerate(C.items()):
        if i%2!=part: continue
        rng=np.random.default_rng(100+i); p=np.clip(f(np.array(S)),0,1); z=[]
        for _ in range(200):
            o=study(rng.binomial(n,p),np.full(8,n),{.5:t}); z.append(o["g",.5])
        z=np.array(z); print(n,k,"held at F=1.25/1.1/1/.8:",[round(float((z<=F*al).mean()),3) for F in (1.25,1.1,1,.8)],flush=True)
