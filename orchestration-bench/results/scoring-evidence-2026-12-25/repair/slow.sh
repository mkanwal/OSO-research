cd /home/user/oso-research/orchestration-bench; export OPENBLAS_NUM_THREADS=1; O=/tmp/claude-0/s/854768145323/scratchpad/laststep/slow; mkdir -p $O; rm -f $O/*
python3 -m pytest tests/test_score.py -m slow --collect-only -q | grep "::" > $O/list
cat $O/list | tr '\n' '\0' | nl -z -w2 -nrz -s'|' | xargs -0 -P4 -I{} bash -c 'x="{}"; nice -n 19 python3 -m pytest "${x#*|}" -q -s -p no:cacheprovider > '$O'/t${x%%|*}.txt 2>&1'
echo done > $O/done
