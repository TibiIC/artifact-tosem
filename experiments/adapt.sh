#!/bin/bash
# Adapt any specification to a violation trace: the search of Algorithm 3 with the paper's settings
# and 1 h limit, then the final step merge(filterPreferred).
#   experiments/adapt.sh --spec S.spectra --trace T.txt --learner fastlas|ilasp --out DIR
# The trace is a list of holds_at/not_holds_at facts, as in input-files/case-studies/spectra/case_study_3.
# Output: DIR/final_specs/ (realisable candidates), DIR/preferred_merged_specs/ (the learned solutions),
# DIR/log.txt, DIR/search.log, DIR/final_step.log.
source "$(dirname "$0")/settings.sh"
while [[ $# -gt 0 ]]; do
    case $1 in
        --spec) SPEC=$2 ;; --trace) TRACE=$2 ;; --learner) LEARNER=$2 ;; --out) DIR=$2 ;;
        *) echo "unknown argument $1" >&2; exit 2 ;;
    esac
    shift 2
done
[[ -f "$SPEC" && -f "$TRACE" && "$LEARNER" =~ ^(fastlas|ilasp)$ && -n "$DIR" ]] || {
    echo "usage: $0 --spec S.spectra --trace T.txt --learner fastlas|ilasp --out DIR" >&2; exit 2; }
mkdir -p "$DIR"
SPEC=$(cd "$(dirname "$SPEC")" && pwd)/$(basename "$SPEC")
TRACE=$(cd "$(dirname "$TRACE")" && pwd)/$(basename "$TRACE")
DIR=$(cd "$DIR" && pwd)
START=$(date +%s)
MARK="spec_repair_search_$$_$(date +%s%N)"
(cd "$CODE" && SPEC_REPAIR_SEARCH_MARK=$MARK timeout --signal=TERM --kill-after=60 "$SEARCH_SECONDS" \
    python -u scripts/adapt.py "$SPEC" "$TRACE" "$LEARNER" "$DIR" > "$DIR/search.log" 2>&1 < /dev/null)
RC=$?
# FastLAS runs in its own session (run_fastlas), out of reach of timeout's signal: see run_search.sh.
for p in /proc/[0-9]*; do
    grep -qsxz "SPEC_REPAIR_SEARCH_MARK=$MARK" "$p/environ" && kill -KILL "${p#/proc/}" 2>/dev/null
done
N=$(ls "$DIR/final_specs" 2>/dev/null | wc -l)
case $RC in
    0) WHAT=finished ;;
    124|137) WHAT="stopped at the 1 h limit" ;;
    *) WHAT="FAILED, see $DIR/search.log" ;;
esac
echo "search: rc=$RC ($WHAT) $(( $(date +%s) - START ))s, $N realisable candidate(s)"
[[ $N -gt 0 ]] || exit 1
"$HERE/run_final_step.sh" "$DIR"
