#!/bin/bash
# Section 6.3 in full: every target of experiments/fixed_targets.tsv five times (run1..run5), each with
# experiments/run_fixed.sh (search, final step with MARCO cores, comparisons on guarantees).
#   experiments/run_all_fixed.sh [parallel jobs, default 1]
# The final step has no time limit by default, as in the paper, and the 25 merges of Arbiter with FastLAS do not
# finish (more than 40 h each). Set FIXED_MERGE_SECONDS (e.g. 3600) to stop each final step at that limit.
# Trivial-start targets need the baseline of their trace (run_all.sh or run_baseline.sh); missing ones are made first.
# Buckworth-start targets run only with BUCKWORTH_DIR set to their answers, laid out as for run_comparisons.py
# --buckworth: $BUCKWORTH_DIR/<case>_<trace>_<FastLAS|ILASP>[_<run>]/final.spectra. The start is their first run's
# answer (no _<run> suffix); the comparison set is every answer of theirs for the target. The paper keeps only the
# distinct answers that are solutions of our problem (Phi_b, RQ2); remove the others from the directory to match it.
source "$(dirname "$0")/settings.sh"
JOBS=${1:-1}
TARGETS=$(grep -v '^#' "$HERE/fixed_targets.tsv" | tail -n +2)
echo "$TARGETS" | awk -F'\t' '$1 == "trivial" {print $2, $3}' | sort -u | while read -r c t; do
    [[ -f "$OUT/trivial_solutions/$BASELINE_RUN/all/${c}_trace${t}/spec_0.spectra" ]] || echo "$HERE/run_baseline.sh $c $t"
done | xargs -P "$JOBS" -I{} bash -c '{}'
for k in 1 2 3 4 5; do
    echo "$TARGETS" | while IFS=$'\t' read -r kind c t l; do
        if [[ $kind == trivial ]]; then
            echo "SPEC_REPAIR_RUN=run$k $HERE/run_fixed.sh $c $t $l"
        elif [[ -n "${BUCKWORTH_DIR:-}" ]]; then
            L=$([[ $l == fastlas ]] && echo FastLAS || echo ILASP)
            START="$BUCKWORTH_DIR/${c}_${t}_${L}/final.spectra"
            [[ -f "$START" ]] || { echo "echo missing $START" ; continue; }
            echo "SPEC_REPAIR_RUN=run$k $HERE/run_fixed.sh $c $t $l --theirs $START $(ls "$BUCKWORTH_DIR"/${c}_${t}_${L}*/final.spectra | tr '\n' ' ')"
        fi
    done
done | xargs -P "$JOBS" -I{} bash -c '{}'
echo "Section 6.3 done: $OUT/fixed.tsv (one line per target and run), $OUT/fixed_assumptions/*/compare.jsonl"
