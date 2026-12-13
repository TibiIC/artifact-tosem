#!/bin/bash
# Section 6.3, guarantee adaptation from fixed assumptions, for one target (experiments/fixed_targets.tsv).
#   experiments/run_fixed.sh <case study> <trace 0-4> <fastlas|ilasp>                       trivial start
#   experiments/run_fixed.sh <case study> <trace 0-4> <fastlas|ilasp> --theirs <final.spectra> [<Phi_b .spectra> ...]
# Trivial start: the assumptions of the baseline's first trivial solution,
#   $OUT/trivial_solutions/$BASELINE_RUN/all/<case>_trace<t>/spec_0.spectra (run experiments/run_baseline.sh first),
#   compared with every trivial solution of that trace.
# Buckworth start (--theirs): the assumptions of Buckworth et al.'s answer for the target, a file you supply (this
#   artifact does not include their tool's outputs; see QUICKSTART.md), compared with the further files you list (the
#   paper: every distinct answer of theirs over their five runs that is a solution of our problem, Phi_b), or with the start.
# Steps: (1) the search: Algorithm 3's guarantee loop from <A_fixed, G>, the paper's settings and 1 h limit;
#   (2) the final step merge(filterPreferred), with MARCO as the unrealisable-cores enumeration of trivialGD
#       (SPEC_REPAIR_TRIVIALGD_CORES=marco, as in the paper's 6.3 merges; FIXED_MERGE_CORES=compare also runs Punch
#       and reports whether the two agree); (3) compare_fixed.py, on guarantees only.
# Output: $OUT/fixed_assumptions/<trivial|theirs>_<case>_<t>_<learner>_<run>/: intermediate.spectra, final_specs/,
#   preferred_specs/, preferred_merged_specs/, compare.jsonl, search.log, final_step.log, compare.log.
# One line per target is appended to $OUT/fixed.tsv: run kind learner case trace seconds rc found merged class.
source "$(dirname "$0")/settings.sh"
CASE=$1 TRACE=$2 LEARNER=$3; shift 3 2>/dev/null
[[ -n "$CASE" && -n "$TRACE" && "$LEARNER" =~ ^(fastlas|ilasp)$ ]] || {
    echo "usage: $0 <case> <trace> <fastlas|ilasp> [--theirs <final.spectra> [<Phi_b .spectra> ...]]" >&2; exit 2; }
KIND=trivial FLAG=() BASE=()
if [[ "${1:-}" == --theirs ]]; then
    KIND=theirs FLAG=(--theirs)
    [[ -f "${2:-}" ]] || { echo "--theirs needs Buckworth et al.'s final.spectra for $CASE trace $TRACE" >&2; exit 2; }
    SRC=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); shift 2
    for P in "$@"; do BASE+=("$(cd "$(dirname "$P")" && pwd)/$(basename "$P")"); done
    [[ ${#BASE[@]} -gt 0 ]] || BASE=("$SRC")
else
    TD="$OUT/trivial_solutions/$BASELINE_RUN/all/${CASE}_trace${TRACE}"
    SRC="$TD/spec_0.spectra"
    [[ -f "$SRC" ]] || { echo "no trivial solution in $TD: run experiments/run_baseline.sh $CASE $TRACE first" >&2; exit 2; }
    BASE=("$TD"/spec_*.spectra)
fi
DIR="$OUT/fixed_assumptions/${KIND}_${CASE}_${TRACE}_${LEARNER}_${SPEC_REPAIR_RUN}"
# A rerun starts from an empty directory; an earlier one is kept beside it.
[[ -e "$DIR" ]] && mv "$DIR" "${DIR}.previous_$(date +%s)"
mkdir -p "$DIR"
cd "$CODE"
START=$(date +%s.%N)
MARK="spec_repair_search_$$_$(date +%s%N)"
SPEC_REPAIR_SEARCH_MARK=$MARK SPEC_REPAIR_LEARNER=$LEARNER timeout --signal=TERM --kill-after=60 "$SEARCH_SECONDS" \
    python -u scripts/run_fixed_assumptions.py "$CASE" "$TRACE" "$SRC" "$DIR" "${FLAG[@]}" > "$DIR/search.log" 2>&1 < /dev/null
RC=$?
# FastLAS runs in its own session: kill whatever still carries the mark (see run_search.sh).
for p in /proc/[0-9]*; do
    grep -qsxz "SPEC_REPAIR_SEARCH_MARK=$MARK" "$p/environ" && kill -KILL "${p#/proc/}" 2>/dev/null
done
SECS=$(python -c "import time; print(f'{time.time() - $START:.1f}')")
N=$(find "$DIR/final_specs" -name "*.spectra" -size +0 2>/dev/null | wc -l)   # not the empty file a search stopped at the limit can leave; the final step also skips cut-off ones
case $RC in
    0) WHAT=finished ;;
    124|137) WHAT="stopped at the limit" ;;
    *) WHAT="FAILED, see $DIR/search.log" ;;
esac
echo "$KIND $CASE t$TRACE $LEARNER: search rc=$RC ($WHAT) ${SECS}s, $N realisable candidate(s)"
M=0 CLASS=--
if [[ $N -gt 0 ]]; then
    # FIXED_MERGE_SECONDS limits the final step (0, the default, is no limit, as in the paper).
    SPEC_REPAIR_TRIVIALGD_CORES=${FIXED_MERGE_CORES:-marco} timeout --signal=TERM --kill-after=30 "${FIXED_MERGE_SECONDS:-0}" \
        python -u scripts/filter_then_merge.py "$DIR" > "$DIR/final_step.log" 2>&1
    FRC=$?
    M=$(ls "$DIR/preferred_merged_specs" 2>/dev/null | wc -l)
    echo "final step (${FIXED_MERGE_CORES:-marco} cores): rc=$FRC, $M learned solution(s)"
    python -u "$HERE/compare_fixed.py" "$DIR" "${FLAG[@]}" "${BASE[@]}" > "$DIR/compare.log" 2>&1
    CLASS=$(grep -o 'class (guarantees): [^;]*' "$DIR/compare.log" | cut -d' ' -f3-)
    tail -1 "$DIR/compare.log"
fi
printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$SPEC_REPAIR_RUN" "$KIND" "$LEARNER" "$CASE" "$TRACE" "$SECS" "$RC" "$N" "$M" "${CLASS:---}" \
    >> "$OUT/fixed.tsv"
