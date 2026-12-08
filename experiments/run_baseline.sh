#!/bin/bash
# The baseline (trivial solutions, Section 6.1) for one benchmark: remove the violated
# assumptions, then remove guarantees along every minimal hitting set of the unrealisable
# cores. GenBuf enumerates cores with MARCO (our implementation, spec_repair/diagnosis/
# all_unrealisable_cores.py); the others with Spectra's Punch algorithm.
#   experiments/run_baseline.sh <case study> <trace 0-4>
# Output: code/tests/test_files/out/trivial_solutions/<baseline run>/all/<case>_trace<t>/spec_<n>.spectra
source "$(dirname "$0")/settings.sh"
CASE=$1 TRACE=$2
# Core enumeration is stopped at the limits of the paper's runs: 1 h on GenBuf, 2 h on the others.
ARGS=(); LIMIT=7200; [[ $CASE == genbuf ]] && ARGS=(--marco) LIMIT=3600
mkdir -p "$OUT/logs"; cd "$CODE"
START=$(date +%s)
timeout --signal=TERM --kill-after=120 "${BASELINE_SECONDS:-$LIMIT}" python -u scripts/generate_trivial_solutions.py \
    "$BASELINE_RUN" --setup case_study_3 --case-study "$CASE" --trace "$TRACE" "${ARGS[@]}" \
    > "$OUT/logs/baseline_${CASE}_${TRACE}.log" 2>&1 < /dev/null
RC=$?
D="$OUT/trivial_solutions/$BASELINE_RUN/all/${CASE}_trace${TRACE}"
N=$(ls "$D"/spec_*.spectra 2>/dev/null | wc -l)
printf '%s\t%s\t%s\t%s\t%s\n' "$CASE" "$TRACE" "$(( $(date +%s) - START ))" "$RC" "$N" >> "$OUT/baseline.tsv"
echo "baseline $CASE t$TRACE: rc=$RC, $N trivial solution(s) in $D"
