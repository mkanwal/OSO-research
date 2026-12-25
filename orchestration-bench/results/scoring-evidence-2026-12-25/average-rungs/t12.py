src=open("t4.py").read().split("if __name__")[0]; exec(src)
if __name__=="__main__":
    with Pool(2) as P:
        for nm in ("hard to choose","0.95^n"):
            r=P.map(slow,[(nm,True,40,100+s) for s in range(6)],chunksize=1); w,n=np.concatenate([x[0] for x in r],1),np.concatenate([x[1] for x in r],1)
            print(nm,"next_rung 5+40, pairs",w.shape[1],"bias,dbias,sd,trial a b held,n-1 a b held",np.round(measure(w,n,fam[nm][0],fam[nm][0]),3).tolist(),"mean runs",n.mean((0,1)).round(1).tolist(),flush=True)
