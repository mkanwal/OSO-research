import subprocess,os,sys
from multiprocessing.pool import ThreadPool
O="/tmp/claude-0/s/854768145323/scratchpad/laststep/slow"; os.chdir("/home/user/oso-research/orchestration-bench"); os.environ["OPENBLAS_NUM_THREADS"]="1"
ids=[l.strip() for l in open(O+"/list")]; pick=sys.argv[1:]
ids=[x for x in ids if not pick or any(p in x for p in pick)]
def go(x):
    with open(O+"/"+x.split("::")[1]+".txt","w") as f: subprocess.run(["nice","-n","19",sys.executable,"-m","pytest",x,"-q","-s","-p","no:cacheprovider"],stdout=f,stderr=f)
ThreadPool(4).map(go,ids,1); open(O+"/done","w").write("done")
