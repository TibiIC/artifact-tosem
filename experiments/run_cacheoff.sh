#!/bin/bash
# RQ3's ablation: every search again with both caches off (realisability verdicts and unrealisable cores), the
# paper's settings otherwise (1 h, the same learners and benchmarks). Searches only: the ablation compares running
# times and the solutions found, not merged solutions.
#   experiments/run_cacheoff.sh [parallel jobs, default 1] [rounds, default 5]
# Round k is labelled cacheoff<k> in the output directory names and in searches.tsv, so it never mixes with run1..run5
# (tables/build_csvs.py and experiments/run_comparisons.py read run1..run5 unless SPEC_REPAIR_RUNS says otherwise).
# A single search: SPEC_REPAIR_SPECTRA_CACHE=0 SPEC_REPAIR_UC_CACHE=0 SPEC_REPAIR_RUN=cacheoff1 \
#                  experiments/run_search.sh <case study> <trace> <fastlas|ilasp>
source "$(dirname "$0")/settings.sh"
JOBS=${1:-1} ROUNDS=${2:-${ROUNDS:-5}}
CASES=${CASES:-amba arbiter colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated}
TRACES=${TRACES:-0 1 2 3 4} LEARNERS=${LEARNERS:-fastlas ilasp}
for k in $(seq 1 "$ROUNDS"); do
    for c in $CASES; do for t in $TRACES; do for l in $LEARNERS; do
        echo "SPEC_REPAIR_SPECTRA_CACHE=0 SPEC_REPAIR_UC_CACHE=0 SPEC_REPAIR_RUN=cacheoff$k $HERE/run_search.sh $c $t $l"
    done; done; done
done | xargs -P "$JOBS" -I{} bash -c '{}'
echo "cache-off searches done: rows labelled cacheoff1..cacheoff$ROUNDS in $OUT/searches.tsv"
