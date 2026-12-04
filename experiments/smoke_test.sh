#!/bin/bash
# Smoke test: one small benchmark end to end, in a few minutes.
#   Minepump, trace 0, FastLAS: search (Algorithm 3), final step merge(filterPreferred),
#   the baseline (trivial solutions), and the RQ1 comparison of the learned solution
#   against each trivial solution.
# Expected (as in the paper's runs): the search finishes (rc=0) with 19 realisable candidates,
# which the final step turns into 1 learned solution; 1 trivial solution; and the comparison
# "A < G = -> left": the learned solution has strictly stronger assumptions and the same
# guarantees, so it is preferred (RQ1 class: success). FastLAS breaks ties nondeterministically, so on other hardware the
# number of realisable candidates can differ slightly; the RQ1 verdict should not.
set -u
source "$(dirname "$0")/settings.sh"
export SPEC_REPAIR_RUN=smoke BASELINE_RUN=smoke   # keeps the smoke test's outputs apart from real runs
export SPEC_REPAIR_JVM_HEAP="${SPEC_REPAIR_JVM_HEAP_SMOKE:-4g}"
T0=$(date +%s)
echo "== 1/4 search: minepump trace 0, FastLAS"
"$HERE/run_search.sh" minepump 0 fastlas
D="$OUT/case_study_3/minepump_trace0_fastlas_ogis_$SPEC_REPAIR_RUN"
echo "== 2/4 final step: merge(filterPreferred)"
"$HERE/run_final_step.sh" "$D"
echo "== 3/4 baseline: trivial solutions"
"$HERE/run_baseline.sh" minepump 0
echo "== 4/4 RQ1: learned solution vs each trivial solution"
FAIL=0
for F in "$D"/preferred_merged_specs/*.spectra; do
    for T in "$OUT/trivial_solutions/$BASELINE_RUN/all/minepump_trace0"/spec_*.spectra; do
        R=$(cd "$CODE" && python scripts/compare_roots.py "$F" "$T" | grep '^RESULT')
        python - "$R" "$(basename "$F")" "$(basename "$T")" <<'PY'
import json, sys
r = json.loads(sys.argv[1][7:])
print(f"   {sys.argv[2]} vs trivial {sys.argv[3]}: A {r['asm']} G {r['gar']} -> {r['preference']}")
PY
        [[ "$R" == *'"preference": "left"'* ]] || FAIL=1
    done
done
echo "== done in $(( $(date +%s) - T0 )) s"
[[ $FAIL == 0 ]] && echo "SMOKE TEST PASSED: the learned solution is preferred to every trivial solution" \
                 || { echo "SMOKE TEST: unexpected verdict, see above"; exit 1; }
