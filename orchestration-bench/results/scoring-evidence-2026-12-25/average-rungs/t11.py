# error from pooled rungs with unequal runs, and what placing saves then
src=open("t4.py").read().split("def slow")[0]; exec(src)
rng=np.random.default_rng(13); M=8000
def pool(w,n):
    M=len(w); cw=np.concatenate([np.zeros((M,1)),np.cumsum(w,1)],1); cn=np.concatenate([np.zeros((M,1)),np.cumsum(n,1)],1); av=np.full((M,8,8),np.nan)
    for k in range(8):
        for j in range(k,8): av[:,k,j]=(cw[:,j+1]-cw[:,k])/(cn[:,j+1]-cn[:,k])
    iso=np.stack([np.stack([np.nanmax(av[:,k,i:],1) for k in range(i+1)],1).min(1) for i in range(8)],1)
    N=((np.abs(iso[:,:,None]-iso[:,None,:])<1e-9)*n[:,None,:]).sum(2); p=(iso*N+.5)/(N+1); return (p*(1-p)/(n-1)).sum(1)
def res(w,n,D):
    d=((w[0]/n[0])-(w[1]/n[1])).sum(1); s=Z*np.sqrt(pool(w[0],n[0])+pool(w[1],n[1])); return 100*(d>s).mean(),100*(d<-s).mean(),100*(abs(d-D)<=s).mean()
def go(p,q,t,how):
    if how=="even": n=np.full((2,M,8),t); return rng.binomial(n,np.stack([p,q])[:,None,:]),n
    return greedy(rng,p,q,8*(t-5),M,how=="shared")
H0=H
for nm,f in [("0.95^n",lambda s:expo(s))]+[(f"slope {k}",lambda s,k=k:logi(k,3.5+s)) for k in(1,2,4)]:
    for g in (.5,1):
        row=[]
        for how in ("even","shared"):
            lo,hi=4,220
            while hi-lo>max(1,hi//40):
                m=(lo+hi)//2
                if m<5: break
                if res(*go(f(g),f(0),m,how),(f(g)-f(0)).sum())[0]>=80: hi=m
                else: lo=m
            row.append(hi)
        print(nm,"gap",g,"pooled error, even/shared needed",row,flush=True)
for nm,p in {"0.95^n":S,"hard":H,"flat .5":np.full(8,.5),"slope 2":logi(2,3.5),"slope 4":logi(4,3.5),"plain steep":ST}.items():
    print("same",nm,{t:np.round(res(*go(p,p,t,"shared"),0)[:2],2).tolist() for t in(6,10,20)},flush=True)
