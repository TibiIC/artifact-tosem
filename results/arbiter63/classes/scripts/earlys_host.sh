#!/bin/bash
# Early-S on one lab host, inputs on local /tmp: earlys_host.sh "<IDs staged from the Mac>" "<run 1-2 IDs to fetch>"
T=/vol/bitbucket/tg4018; E=$T/exp_2026-12-09_arbiter; W=/tmp/tg4018_earlys
BL=$E/base/art/code/tests/test_files/out/trivial_solutions/punch_2026-12-10/all
cd $W
for t in 0 1 2 3 4; do mkdir -p baseline/arbiter_trace$t; cp $BL/arbiter_trace$t/spec_*.spectra baseline/arbiter_trace$t/; done
echo "$(date +%F_%T) baselines: $(ls baseline/*/ | grep -c spectra)"
( for I in $2; do mkdir -p $I; cp -r $E/fixed/out/$I/preferred_specs $I/; done; touch fetched ) &
F=$!
set +u; source $E/fixed/search_env.sh > /dev/null 2>&1; set -u
export PYTHONPATH=$E/fixed/art/code
bash $T/ch8ext_2026-12-10/memcap.sh $W/mem_A.log nice -n 19 python -u $W/early_s2.py $E/fixed/art/code $W $1 > $W/verdicts_A.log 2>&1
echo "$(date +%F_%T) A rc=$?"
wait $F
bash $T/ch8ext_2026-12-10/memcap.sh $W/mem_B.log nice -n 19 python -u $W/early_s2.py $E/fixed/art/code $W $2 > $W/verdicts_B.log 2>&1
echo "$(date +%F_%T) B rc=$?"
