from lib import *
import pickle, sys, time
from multiprocessing import Pool
fam={"0.95^n":lambda s:expo(s),"slope 1":lambda s:logi(1,3.5+s),"slope 2":lambda s:logi(2,3.5+s),"slope 4":lambda s:logi(4,3.5+s)}
S=np.array([.861,.822,.732,.626,.518,.364,.244,.135]); B3=np.array([.998,.992,.98,.953,.888,.773,.558,.353])
jobs=[]
for f in fam:
    for g in (0,.5,1,2):
        ns=[5,10,20,40,80,160]
        if f=="0.95^n": ns+=[120,200,320]
        if g==2: ns=[n for n in ns if n<=80]
        jobs+=[(f,g,n) for n in ns]
jobs+=[("slips",2.22,n) for n in (5,10,20)]
def run(j):
    f,g,n=j; p,q=(B3,S) if f=="slips" else (fam[f](g),fam[f](0)); rng=np.random.default_rng(abs(hash((round(g*10),n,len(f),f[-1]=="1",f[-1]=="2")))%2**32)
    N=1000 if f=="slips" else 400; out=[]
    for i in range(N):
        a=rng.binomial(n,p); b=rng.binomial(n,q); fa,fb=fit(a,n),fit(b,n)
        d=(a-b).sum()/n; s1=np.sqrt(se2(a,n)+se2(b,n)); s2=np.sqrt(se2(a,n,"n-1")+se2(b,n,"n-1"))
        out.append((*lr(fa,fb),*lr_sum(fa,fb),d,s1,s2,d-(p-q).sum()))
    return j,np.array(out)
if __name__=="__main__":
    run(("slope 4",0,5)) 
    with Pool(2) as P: res={}; t=time.time(); [res.__setitem__(j,o) or pickle.dump(res,open("t2.pkl","wb")) for j,o in P.imap_unordered(run,sorted(jobs,key=lambda j:-j[2]))]
    print("done",time.time()-t)
