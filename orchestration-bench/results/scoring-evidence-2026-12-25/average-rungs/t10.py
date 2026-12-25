# runs per rung needed (80%, n-1 error) by placing: even, shared by variance after 5 each, own by variance; and false winners
src=open("t4.py").read().split("def slow")[0]; exec(src)
rng=np.random.default_rng(12); M=12000
def even(p,q,t): n=np.full((2,M,8),t); return rng.binomial(n,np.stack([p,q])[:,None,:]),n
def go(p,q,t,how): return even(p,q,t) if how=="even" else greedy(rng,p,q,8*(t-5),M,how=="shared")
for nm,f in [("0.95^n",lambda s:expo(s))]+[(f"slope {k}",lambda s,k=k:logi(k,3.5+s)) for k in(1,2,4)]:
    for g in (.5,1,2):
        row=[]
        for how in ("even","shared","own"):
            lo,hi=5,260
            if measure(*go(f(g),f(0),5,how),f(g),f(0))[6]>=80: row.append("5"); continue
            while hi-lo>max(1,hi//40):
                m=(lo+hi)//2
                if measure(*go(f(g),f(0),m,how),f(g),f(0))[6]>=80: hi=m
                else: lo=m
            row.append(hi)
        print(nm,"gap",g,"needed even/shared/own",row,flush=True)
    for t in (10,20,40):
        print("   same setups, avg",t,"false two-sided n-1:",{h:round(sum(measure(*go(f(0),f(0),t,h),f(0),f(0))[6:8]),2) for h in("even","shared","own")},flush=True)
