import sys,json,time; sys.dont_write_bytecode=True; sys.path.insert(0,"/home/user/oso-research/orchestration-bench")
from orchbench import audit; from pathlib import Path
import shutil
D=Path(sys.argv[1]); t=time.time()
f=D/"r/practice-toy"; exp=json.loads((f/"experiment.json").read_text())
res=[json.loads(x) for x in (f/"results.jsonl").read_text().splitlines()]
print("replay only, new:",audit._missing(exp,res,None)[:3],time.time()-t)
from orchbench import score
o=Path("runs/before-rescoring/practice-toy"); e2=json.loads((o/"experiment.json").read_text()); r2=[json.loads(x) for x in (o/"results.jsonl").read_text().splitlines()]
m=audit._missing(e2,r2,None); print("replay old:",len(m),m[:2])
m=audit._missing(exp,res,lambda *a:4); print("replay with a wrong chooser:",len(m))
