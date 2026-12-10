#!/bin/bash
# Arbiter 6.2 final step (10 Dec): merge(filterPreferred) on every wave-A main search with learned solutions, as the
# published 6.2 final step (run_pp.py, 1-2 Dec): copies of final_specs/ in final_in_r<k>/<run>/, the run's own clone's
# scripts/filter_then_merge.py (a125330 = 544f783 + Lift data), its search_env.sh (SPEC_REPAIR_MINIMISE_CORES=1),
# sequential, 3 h cap each, one row per run in final_step62.tsv (name, n final specs, seconds, rc, status).
# Lab host, nice 19. The wave-A output directories are not written to.
#     nohup setsid bash final_step62.sh > logs/final_step62.out 2>&1 &
E=/vol/bitbucket/tg4018/exp_2026-12-09_arbiter
TSV=$E/final_step62.tsv
mkdir -p $E/logs/final_step62
for k in 1 2 3 4 5; do
    S=$E/main_r$k/SpecRepair
    for run in $S/tests/test_files/out/case_study_3/arbiter_*_ogis_2026-12-10; do
        name=$(basename $run); n=$(ls $run/final_specs/*.spectra 2>/dev/null | wc -l)
        [[ $n -eq 0 ]] && { printf "r%s\t%s\t0\t\t\tno learned solutions\n" $k $name >> $TSV; continue; }
        D=$E/final_in_r$k/$name
        [[ -d $D/preferred_merged_specs ]] && continue
        mkdir -p $D/final_specs && cp $run/final_specs/*.spectra $D/final_specs/
        t0=$(date +%s.%N)
        ( set +u; source $E/main_r$k/search_env.sh > /dev/null 2>&1; cd $S && \
          timeout --kill-after=60 10800 nice -n 19 python -u scripts/filter_then_merge.py $D ) > $E/logs/final_step62/r${k}_$name.log 2>&1
        rc=$?
        st=$([[ $rc -eq 0 ]] && echo finished || ([[ $rc -eq 124 ]] && echo "unfinished (limit 10800s)" || echo "failed rc=$rc"))
        printf "r%s\t%s\t%s\t%.1f\t%s\t%s\n" $k $name $n "$(awk -v a=$t0 -v b=$(date +%s.%N) 'BEGIN{print b-a}')" $rc "$st" >> $TSV
        echo "$(date +%T) r$k $name $st"
    done
done
echo "$(date +%T) all done"
