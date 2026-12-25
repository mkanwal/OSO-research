import sys,json,time; sys.dont_write_bytecode=True; sys.path.insert(0,"/home/user/oso-research/orchestration-bench")
from pathlib import Path
from orchbench import score,report
for f in sys.argv[1:]:
    f=Path(f); t=time.time(); old=json.loads((f/"scores.json").read_text()) if (f/"scores.json").exists() else None
    try:
        s=score.score_experiment(f); print(f.name,"scored; same as stored:",json.loads((f/"scores.json").read_text())==old,round(time.time()-t))
        for c in s["cells"]:
            print(c["ladder"],c["budget_usd"],{k:(v["wins"],v["runs"]) for k,v in c["setups"].items()})
            for x in c["contrasts"]: print("  ",x["team"],x["baseline"],x["half"],x["firm"])
    except ValueError as e: print(f, "REFUSED",e)
