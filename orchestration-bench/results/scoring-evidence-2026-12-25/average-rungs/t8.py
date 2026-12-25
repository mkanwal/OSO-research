# rules that hold back a win when the hard half (13,19,28,40) points the other way
src=open("t6.py").read().split('print("case |')[0]; exec(src)
rng=np.random.default_rng(8); M=60000
P={**{k:v for k,v in cases.items()},"0.95^n one rung":(expo(1),expo(0)),"0.95^n two":(expo(2),expo(0)),"slope 1 one":(logi(1,4.5),logi(1,3.5)),"slope 2 one":(logi(2,4.5),logi(2,3.5)),"0.9 v 0.95 (low ladder)":(expo(0),.9**np.array(R)),"gain only on easy half":(W([.99,.98,.95,.9,.5,.3,.1,0]),W([.8,.7,.6,.5,.5,.3,.1,0]))}
print("n: % sum names a | and hard half not significantly for b | and hard half estimate not below 0 | hard half estimate not below 0 by over half a rung")
for nm,(a,b) in P.items():
    row=f"{nm:46}"
    for n in (5,10,20,40,100):
        A,B=rng.binomial(n,a,(M,8)),rng.binomial(n,b,(M,8)); v=lambda i:np.sqrt(se2(A[:,i:],n,"n-1")+se2(B[:,i:],n,"n-1")); d=(A-B).sum(1)/n; h=(A-B)[:,4:].sum(1)/n
        w=d>Z*v(0); row+=f" | {n}: "+" ".join(f"{100*x.mean():.0f}" for x in (w,w&(h>-Z*v(4)),w&(h>=0)))
    print(row)
