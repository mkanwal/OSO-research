import json,sys,numpy as np
R="/home/user/oso-research/orchestration-bench/results/"
a,b=(json.load(open(R+f"practice-2026-12-24{x}/summary.json")) for x in("","-rescored"))
get=lambda s:s.get("studies",s)
A,B=get(a),get(b)
for S in "BACDE":
    if S in B:
        for m,n in zip(A[S]["marks"],B[S]["marks"]): print(S,"|",m["mark"],"|",m["got"],m["met"],"|",n["got"],n["met"])
for nm,X in(("old",A["C"]),("new",B["C"])):
    on=[c for c in X["coverage"] if c["state"]=="on"]; h=[c["held"]/c["trials"] for c in on]
    print(nm,"rows",len(on),"held mean %.1f min %.1f under90 %d under93 %d"%(100*np.mean(h),100*min(h),sum(x<.9 for x in h),sum(x<.93 for x in h)))
    for q in(.5,.8):
        for d,l in(("5 per rung",.2),("5 per rung + 40 placed",.15),("100 per rung",.15)):
            r=[c for c in on if c["q"]==q and c["design"]==d]; print("  ",q,d,"n",len(r),"held %.1f min %.1f"%(100*np.mean([c["held"]/c["trials"] for c in r]),100*min(c["held"]/c["trials"] for c in r)),"median width %.2f mean %.2f"%(np.median([c["width"] for c in r]),np.mean([c["width"] for c in r])),"over bias",sum(abs(c["bias"])>l for c in r),"worst %+.2f"%max((c["bias"] for c in r),key=abs),[(c["world"][:8],c["curve"][:9],round(c["bias"],2)) for c in r if abs(c["bias"])>l] if q==.5 else "")
    for d in("5 per rung","5 per rung + 40 placed","100 per rung"):
        big=[w for w in X["winners"] if w["design"]==d and abs(w["gap"])>=.5]; sm=[w for w in X["winners"] if w["design"]==d and abs(w["gap"])<.5]
        print("  winners",d,"right, gaps .5+: %.0f%%"%(100*np.mean([w["right"]/w["trials"] for w in big])),"wrong big max %.1f small max %.1f"%(100*max(w["wrong"]/w["trials"] for w in big),100*max(w["wrong"]/w["trials"] for w in sm)))
    off=[c for c in X["coverage"] if c["state"]!="on"]; print("  off ladder said right %.1f min %.1f"%(100*np.mean([c["state_right"]/c["trials"] for c in off]),100*min(c["state_right"]/c["trials"] for c in off)))
    print("  low:",sorted((round(c["held"]/c["trials"],3),c["world"][:9],c["curve"][:9],c["design"],c["q"]) for c in on)[:5])
if "E" in B:
    for m,n in zip(A["E"]["gaps"],B["E"]["gaps"]): print(m["slope"],m["gap"],m["how"],[round(x*100) for x in m["chance"]],m["needed"],"|",[round(x*100) for x in n["chance"]],n["needed"])
    print([m["needed"]==n["needed"] for m,n in zip(A["E"]["costs"],B["E"]["costs"])],[n["needed"] for n in B["E"]["costs"]])
