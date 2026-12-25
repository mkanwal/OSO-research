from lib import *
rng=np.random.default_rng(21)
R2=np.array(R,float)
def cross(p,q=.5,steps=R):
    x=np.log2(steps)
    if p[0]<q: return 0.
    for i in range(len(p)-1):
        if p[i]>=q>p[i+1]: return 2**(x[i]+(p[i]-q)/(p[i]-p[i+1])*(x[i+1]-x[i]))
    return np.inf
W=np.array
cases={
"1 reliable to 13 v flat":(W([1,1,1,1,.95,.3,0,0]),W([.8,.78,.74,.68,.62,.55,.48,.35])),
"2 practice hard-to-choose: bo3 pick v manager":(W([.995,.99,.977,.959,.861,.229,0,0]),W([.823,.785,.74,.668,.623,.583,.331,.019])),
"3 practice hard-to-choose: single v bo3 pick":(W([.818,.776,.722,.672,.651,.624,.6,.399]),W([.995,.99,.977,.959,.861,.229,0,0])),
"4 easy losses outweigh hard gains":(W([1,1,1,.95,.8,.45,.1,0]),W([.7,.68,.66,.63,.6,.56,.52,.3])),
"5 both over 50% at 40":(W([1,1,1,1,1,.98,.95,.9]),W([1,1,.98,.95,.9,.8,.7,.55])),
"6 both under 50% at 3":(W([.45,.38,.3,.2,.1,.05,0,0]),W([.2,.15,.1,.05,0,0,0,0])),
"7 wins only at the hardest rung":(W([1,1,1,1,.95,.85,.7,.45]),W([1,1,1,1,1,.95,.8,.1])),
"8 tiny crossing gap, big sum gap":(W([1,1,1,1,1,.51,.45,.4]),W([.7,.65,.6,.57,.54,.52,.1,0])),
}
def sums(p,n=None): return p.sum()
print("case | sum a,b | 50% a,b | 80% a,b | hard-half diff | sum: %a %b %b-ahead-on-hard at 5,10,40 | crossing %a %b at 5,40")
for nm,(a,b) in cases.items():
    row=f"{nm:46} | {a.sum():.2f} {b.sum():.2f} | {cross(a):.1f} {cross(b):.1f} | {cross(a,.8):.1f} {cross(b,.8):.1f} | {(a-b)[4:].sum():+.2f} |"
    for n in (5,10,40):
        A,B=rng.binomial(n,a,(50000,8)),rng.binomial(n,b,(50000,8)); s=Z*np.sqrt(se2(A,n,"n-1")+se2(B,n,"n-1")); d=(A-B).sum(1)/n
        sh=Z*np.sqrt(se2(A[:,4:],n,"n-1")+se2(B[:,4:],n,"n-1")); dh=(A-B)[:,4:].sum(1)/n
        row+=f" {100*(d>s).mean():.0f}/{100*(d<-s).mean():.0f} hard {100*(dh>sh).mean():.0f}/{100*(dh<-sh).mean():.0f};"
    row+=" |"
    for n in (5,40):
        T=np.array([lr(fit(rng.binomial(n,a),n),fit(rng.binomial(n,b),n)) for _ in range(300)]); row+=f" {100*(T[:,0]>score._allowed(.975)).mean():.0f}/{100*(T[:,1]>score._allowed(.975)).mean():.0f};"
    print(row,flush=True)
print("\nrung set: flips of the sum's verdict")
def show(nm,a,b,a60,b60):
    print(f"{nm}: all 8 {(a-b).sum():+.2f}, without 40 {(a-b)[:-1].sum():+.2f}, without 28 and 40 {(a-b)[:-2].sum():+.2f}, with 60 {(a-b).sum()+a60-b60:+.2f}")
show("case 1",*cases["1 reliable to 13 v flat"],0,.27); show("case 3",*cases["3 practice hard-to-choose: single v bo3 pick"],.2,0); show("case 7",*cases["7 wins only at the hardest rung"],.25,.0)
def rand():
    t=rng.integers(3)
    if t==0: return .3**(0)*(1-rng.uniform(0,.5))*logi(rng.uniform(.4,5),rng.uniform(1,8),R+(60,))
    if t==1: return rng.uniform(.88,.985)**np.array(R+(60,),float)
    lost=rng.uniform(.1,.6); return (1-lost*(1-np.exp(-np.array(R+(60,))*rng.uniform(.02,.4))))*logi(rng.uniform(2,6),rng.uniform(2,8),R+(60,))
n=0; c=dict(opp=0,opp5=0,f40=0,f40big=0,f60=0,f60big=0,big=0)
P=[rand() for _ in range(3000)]
for i in range(0,3000,2):
    a,b=P[i],P[i+1]; d=(a-b)[:8].sum(); x=[np.clip(cross(v[:8]),3,40) for v in(a,b)]; cg=np.log2(x[0]/x[1])/UNIT; n+=1
    big=abs(d)>.5; c["big"]+=big; c["opp"]+=d*cg<0 and abs(cg)>.25; c["opp5"]+=big and d*cg<0 and abs(cg)>.25
    e=(a-b)[:7].sum(); f=(a-b).sum(); c["f40"]+=d*e<0; c["f60"]+=d*f<0; c["f40big"]+=big and d*e<0; c["f60big"]+=big and d*f<0
print("random pairs",n,{k:round(100*v/n,1) for k,v in c.items()})
print("\nweights: runs per rung for one rung apart at 80% (normal formula)")
v=lambda p:p*(1-p)
for nm,(a,b) in {"0.95^n":(expo(1),expo(0)),"slope 1":(logi(1,4.5),logi(1,3.5)),"slope 2":(logi(2,4.5),logi(2,3.5)),"slope 4":(logi(4,4.5),logi(4,3.5))}.items():
    o={}
    for k,w in {"sum":np.ones(8),"by steps":np.array(R,float),"by log2 steps":np.log2(R),"hard four":np.r_[np.zeros(4),np.ones(4)]}.items():
        o[k]=round((Z+.8416)**2*((w**2)*(v(a)+v(b))).sum()/(w*(a-b)).sum()**2)
    ds=(a-b); vv=v(a)+v(b); o["best possible weights (known curves)"]=round((Z+.8416)**2/(ds**2/vv).sum()); print(nm,o)
