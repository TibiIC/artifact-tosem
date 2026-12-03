#!/bin/bash
# One search, with the paper's settings and its 1 h limit.
#   experiments/run_search.sh <case study> <trace 0-4> <fastlas|ilasp>
# Output: code/tests/test_files/out/case_study_3/<case>_trace<t>[_fastlas]_ogis_<run>/
#   final_specs/   the realisable candidates the search returned (the paper's Found), solution_order.tsv, log.txt, status.txt
# One line per search is appended to $OUT/searches.tsv: run learner case trace seconds rc solutions.
source "$(dirname "$0")/settings.sh"
CASE=$1 TRACE=$2 LEARNER=$3
[[ -n "$CASE" && -n "$TRACE" && "$LEARNER" =~ ^(fastlas|ilasp)$ ]] || { echo "usage: $0 <case> <trace> <fastlas|ilasp>" >&2; exit 2; }
mkdir -p "$OUT/logs"
TAG=$([[ $LEARNER == fastlas ]] && echo _fastlas)
DIR="$OUT/case_study_3/${CASE}_trace${TRACE}${TAG}_ogis_${SPEC_REPAIR_RUN}"
LOG="$OUT/logs/${CASE}_${TRACE}_${LEARNER}.log"
cd "$CODE"
START=$(date +%s.%N)
SPEC_REPAIR_LEARNER=$LEARNER timeout --signal=TERM --kill-after=60 "$SEARCH_SECONDS" \
    python -u -m unittest "tests.test_main.test_case_study_3.TestCaseStudy3.test_case_study_3_${CASE}_${TRACE}_syn" \
    > "$LOG" 2>&1 < /dev/null
RC=$?
SECS=$(python -c "import time; print(f'{time.time() - $START:.1f}')")
N=$(ls "$DIR/final_specs" 2>/dev/null | wc -l)
printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$SPEC_REPAIR_RUN" "$LEARNER" "$CASE" "$TRACE" "$SECS" "$RC" "$N" >> "$OUT/searches.tsv"
echo "$CASE t$TRACE $LEARNER: rc=$RC ($([[ $RC == 124 || $RC == 137 ]] && echo 'stopped at the 1 h limit' || echo finished)) ${SECS}s, $N realisable candidate(s) in $DIR"
