import pickle,sys,numpy as np
D=pickle.load(open(sys.argv[1],"rb")); det=len(sys.argv)>2
des=sorted({k[1:] for k in D}); names=sorted({k[0] for k in D})
W=[n for n in names if n[:2]=="W "]
for grp,ns in (("worlds",W),("shelves/two drops",[n for n in names if "shelf" in n or "drops" in n or "early drop" in n or "plateau" in n]),("rest",[n for n in names if n[:2]!="W " and not("shelf" in n or "drops" in n or "early drop" in n or "plateau" in n)])):
    print("==",grp,len(ns))
    for d in des:
        for q in(.5,.8):
            s=f"{d} {q}: "; ks=sorted({k[1] for n in ns for k in D.get((n,*d),[{}])[0] if k[0]==q and k[1]!="bias"})
            for k in ks:
                h=[np.mean([r[q,k][0] for r in D[n,*d]]) for n in ns if (n,*d) in D and (q,k) in D[n,*d][0]]
                wi=[np.median([r[q,k][1] for r in D[n,*d]]) for n in ns if (n,*d) in D and (q,k) in D[n,*d][0]]
                s+=f"| {k}: {100*np.mean(h):.1f} min {100*min(h):.0f} <90:{sum(x<.9 for x in h)} w{np.mean(wi):.2f} "
            print(s)
            if q==.5:
                ks=sorted({k[2] for n in ns for k in D.get((n,*d),[{}])[0] if k[0]==q and k[1]=="bias"}); s="   bias: "
                for k in ks:
                    b=[np.mean([r[q,"bias",k] for r in D[n,*d]]) for n in ns if (n,*d) in D]; sd=[np.std([r[q,"bias",k] for r in D[n,*d]]) for n in ns if (n,*d) in D]
                    s+=f"| {k}: mean abs {np.mean(np.abs(b)):.2f} worst {max(b,key=abs):+.2f} sd {np.mean(sd):.2f} "
                print(s)
        s=f"{d} winners: "
        for k in sorted({k[1] for n in ns for k in D.get((n,*d),[{}])[0] if k[0]=="gap0"}):
            g=[np.mean([r["gap0",k] is not None for r in D[n,*d]]) for n in ns if (n,*d) in D and ("gap0",k) in D[n,*d][0]]
            u=[np.mean([r["up1",k]=="b" for r in D[n,*d]]) for n in ns if (n,*d) in D and ("up1",k) in D[n,*d][0]]
            s+=f"| {k}: wrong {100*np.mean(g):.1f} max {100*max(g):.0f} right {100*np.mean(u):.0f} "
        print(s)
