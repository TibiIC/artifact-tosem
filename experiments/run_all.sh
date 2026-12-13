#!/bin/bash
# The full evaluation: every search (12 specifications x 5 traces x 2 learners) five times,
# the baseline for every case study, and the final step on every search that returned solutions.
#   experiments/run_all.sh [parallel jobs, default 1]
# Runs k = 1..ROUNDS (default 5) are labelled run1, run2, ... in the output directory names. CASES, TRACES, LEARNERS and
# ROUNDS in the environment narrow the set (./evaluate.sh sets them from experiments.conf).
# The paper's runs used one dedicated core per search (AMD EPYC 7742, 48 GB, 40 GB Java heap);
# with fewer cores or less memory, run fewer jobs in parallel. Expected time: see QUICKSTART.md.
source "$(dirname "$0")/settings.sh"
JOBS=${1:-1}
CASES=${CASES:-amba arbiter colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated}
TRACES=${TRACES:-0 1 2 3 4} LEARNERS=${LEARNERS:-fastlas ilasp}
for k in $(seq 1 "${ROUNDS:-5}"); do
    for c in $CASES; do for t in $TRACES; do for l in $LEARNERS; do
        echo "SPEC_REPAIR_RUN=run$k $HERE/run_search.sh $c $t $l"
    done; done; done
done | xargs -P "$JOBS" -I{} bash -c '{}'
for c in $CASES; do for t in $TRACES; do echo "$HERE/run_baseline.sh $c $t"; done; done | xargs -P "$JOBS" -I{} bash -c '{}'
for d in "$OUT"/case_study_3/*_ogis_run*; do
    [[ -n "$(ls "$d/final_specs" 2>/dev/null)" ]] && echo "$HERE/run_final_step.sh $d"
done | xargs -P "$JOBS" -I{} bash -c '{}'
echo "all searches, baselines and final steps done; next: python experiments/run_comparisons.py"
