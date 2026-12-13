#!/bin/bash
# decide_chain.sh <ID>...: test (a) then (i)/(ii) per search, inputs on local /tmp (13 Dec, Tibi via thesis session)
T=/vol/bitbucket/tg4018; E=$T/exp_2026-12-09_arbiter; W=/tmp/tg4018_earlys
set +u; source $E/fixed/search_env.sh > /dev/null 2>&1; set -u
export PYTHONPATH=$E/fixed/art/code SPEC_REPAIR_TMP=/tmp
for I in "$@"; do
    bash $T/ch8ext_2026-12-10/memcap.sh $W/mem_ds_$I.log nice -n 19 python -u $W/decide_s.py $E/fixed/art/code $W $I > $W/ds_$I.log 2>&1
    bash $T/ch8ext_2026-12-10/memcap.sh $W/mem_decide_$I.log nice -n 19 python -u $W/decide_class.py $E/fixed/art/code $W $I > $W/decide_$I.log 2>&1
done
echo "$(date +%F_%T) chain done"
