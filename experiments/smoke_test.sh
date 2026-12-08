#!/bin/bash
# Smoke test: one small benchmark end to end, with both learners, in a few minutes.
#   Minepump, trace 0, FastLAS and ILASP: search (Algorithm 3), final step merge(filterPreferred),
#   the baseline (trivial solutions), and the RQ1 comparison of each learned solution
#   against each trivial solution.
# Expected (as in the paper's runs): both searches finish (rc=0), with 19 realisable candidates for
# FastLAS and 12 for ILASP, which the final step turns into 1 learned solution each; 1 trivial
# solution; and for each learner the comparison "A < G = -> left": the learned solution has strictly
# stronger assumptions and the same guarantees, so it is preferred (RQ1 class: success). FastLAS breaks
# ties nondeterministically, so on other hardware the number of realisable candidates can differ
# slightly; the RQ1 verdicts should not.
set -u
source "$(dirname "$0")/settings.sh"
export SPEC_REPAIR_RUN=smoke BASELINE_RUN=smoke   # keeps the smoke test's outputs apart from real runs
export SPEC_REPAIR_JVM_HEAP="${SPEC_REPAIR_JVM_HEAP_SMOKE:-4g}"
T0=$(date +%s)
D_FASTLAS="$OUT/case_study_3/minepump_trace0_fastlas_ogis_$SPEC_REPAIR_RUN"
D_ILASP="$OUT/case_study_3/minepump_trace0_ogis_$SPEC_REPAIR_RUN"
echo "== 1/5 search: minepump trace 0, FastLAS"
"$HERE/run_search.sh" minepump 0 fastlas
echo "== 2/5 search: minepump trace 0, ILASP"
"$HERE/run_search.sh" minepump 0 ilasp
echo "== 3/5 final step: merge(filterPreferred)"
"$HERE/run_final_step.sh" "$D_FASTLAS"
"$HERE/run_final_step.sh" "$D_ILASP"
echo "== 4/5 baseline: trivial solutions"
"$HERE/run_baseline.sh" minepump 0
echo "== 5/5 RQ1: each learned solution vs each trivial solution"
FAIL=0
for D in "$D_FASTLAS" "$D_ILASP"; do
    LEARNER=$([[ $D == "$D_FASTLAS" ]] && echo FastLAS || echo ILASP)
    FS=("$D"/preferred_merged_specs/*.spectra)
    [[ -e "${FS[0]}" ]] || { echo "   $LEARNER: no learned solution"; FAIL=1; continue; }
    for F in "${FS[@]}"; do
        for T in "$OUT/trivial_solutions/$BASELINE_RUN/all/minepump_trace0"/spec_*.spectra; do
            R=$(cd "$CODE" && python scripts/compare_roots.py "$F" "$T" | grep '^RESULT')
            python - "$R" "$LEARNER" "$(basename "$F")" "$(basename "$T")" <<'PY'
import json, sys
r = json.loads(sys.argv[1][7:])
print(f"   {sys.argv[2]} {sys.argv[3]} vs trivial {sys.argv[4]}: A {r['asm']} G {r['gar']} -> {r['preference']}")
PY
            [[ "$R" == *'"preference": "left"'* ]] || FAIL=1
        done
    done
done
echo "== done in $(( $(date +%s) - T0 )) s"
[[ $FAIL == 0 ]] && echo "SMOKE TEST PASSED: with both learners, the learned solution is preferred to every trivial solution" \
                 || { echo "SMOKE TEST: unexpected verdict, see above"; exit 1; }
