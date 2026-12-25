from lib import *
import time
rng=np.random.default_rng(1)
t=time.time(); fit([5]*8,5); lr(fit([5]*8,5),fit([5,5,5,5,3,2,0,0],5)); print("setup",time.time()-t)
bad=0; t=time.time(); tc=0
for i in range(150):
    n=int(rng.choice([5,20,100])); a=rng.binomial(n,expo(rng.uniform(0,3))); b=rng.binomial(n,logi(1,rng.uniform(2,5)))
    fa,fb=fit(a,n),fit(b,n); T=lr(fa,fb); w="a" if T[0]>score._allowed(.975) else "b" if T[1]>score._allowed(.975) else None
    t1=time.time(); c=score.compare(fa,fb,.5,.975).winner; tc+=time.time()-t1; bad+=c!=w
print("disagree",bad,"per pair mine",(time.time()-t-tc)/150,"compare",tc/150)
