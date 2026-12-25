import pickle; from lib import *
r=pickle.load(open("t2.pkl","rb")); lim=score._allowed(.975)
print("allowed",lim,"n jobs",len(r))
def cal(c0,frm):   # threshold with 2.5% false winners on identical setups, pooled over n<=.. per family
    return None
null={}
for (f,g,n),o in r.items():
    if g==0: null[f,n]=np.maximum(o[:,0],o[:,1]),np.maximum(o[:,2],o[:,3])
print("identical setups, false winner %, crossing / fit-based sum / trial error / n-1 error")
for f in dict.fromkeys(k[0] for k in null):
    for n in sorted(k[1] for k in null if k[0]==f):
        o=r[f,0,n]; print(f,n,f"{100*(null[f,n][0]>lim).mean():.1f} {100*(null[f,n][1]>lim).mean():.1f} {100*(abs(o[:,4])>Z*o[:,5]).mean():.1f} {100*(abs(o[:,4])>Z*o[:,6]).mean():.1f} | crossing: threshold for 2.5%: {np.quantile(null[f,n][0],.975):.2f}")
print("\nright winner %: crossing now | crossing, threshold tuned to 2.5% false on identical | fitted curves, sum | sum trial | sum n-1 || wrong crossing, sum")
for f,g,n in sorted(r,key=lambda k:(k[0],k[1],k[2])):
    if g==0: continue
    o=r[f,g,n]; t=np.quantile(null[f,n][0],.975) if (f,n) in null else np.nan
    print(f"{f:8} gap {g:4} n={n:3}: {100*(o[:,0]>lim).mean():5.1f} | {100*(o[:,0]>t).mean():5.1f} | {100*(o[:,2]>lim).mean():5.1f} | {100*(o[:,4]>Z*o[:,5]).mean():5.1f} | {100*(o[:,4]>Z*o[:,6]).mean():5.1f} || {100*(o[:,1]>lim).mean():.1f} {100*(o[:,4]<-Z*o[:,6]).mean():.1f}")
