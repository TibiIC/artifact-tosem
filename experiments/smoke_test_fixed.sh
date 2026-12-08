#!/bin/bash
# Smoke test of Section 6.3: one small trivial-start target end to end, in about 10 minutes.
#   PCar, trace 0, FastLAS: the baseline (trivial solutions), then experiments/run_fixed.sh: the search from
#   <A_fixed, G> (the first trivial solution's assumptions, the original guarantees) with a 5-minute limit instead
#   of the paper's hour, the final step merge(filterPreferred) with its cores enumerated by MARCO and, to check it,
#   also by Punch (FIXED_MERGE_CORES=compare), and the comparison of the learned solutions with every trivial
#   solution on guarantees.
# Expected: the search stops at the limit with realisable candidates (11 in our run); filterPreferred keeps several
# whose union is unrealisable, so the final step enumerates its cores (4) and returns one learned solution per
# minimal hitting set (5), with MARCO and Punch agreeing on every enumeration; every learned solution is compared
# with both trivial solutions. FastLAS breaks ties nondeterministically, so the counts can differ on other hardware;
# the checks below do not depend on them. The class is not printed: after 5 minutes it depends on how far the search
# got, and it can contradict the paper's (success, after the full hour of the paper's runs).
set -u
source "$(dirname "$0")/settings.sh"
export SPEC_REPAIR_RUN=smoke BASELINE_RUN=smoke   # keeps the smoke test's outputs apart from real runs
export SPEC_REPAIR_JVM_HEAP="${SPEC_REPAIR_JVM_HEAP_SMOKE:-4g}"
export SEARCH_SECONDS="${SEARCH_SECONDS_SMOKE:-300}" FIXED_MERGE_CORES=compare
T0=$(date +%s)
echo "== 1/2 baseline: trivial solutions of pcar trace 0"
"$HERE/run_baseline.sh" pcar 0
echo "== 2/2 Section 6.3 target: pcar trace 0, FastLAS, trivial start (search limit ${SEARCH_SECONDS}s)"
"$HERE/run_fixed.sh" pcar 0 fastlas | grep -v '^class (guarantees)'
D="$OUT/fixed_assumptions/trivial_pcar_0_fastlas_$SPEC_REPAIR_RUN"
echo "== done in $(( $(date +%s) - T0 )) s"
N=$(ls "$D/final_specs" 2>/dev/null | wc -l)
M=$(ls "$D/preferred_merged_specs" 2>/dev/null | wc -l)
B=$(ls "$OUT/trivial_solutions/$BASELINE_RUN/all/pcar_trace0"/spec_*.spectra 2>/dev/null | wc -l)
CALLS=$(grep -c '^TRIVIALGD_CORES' "$D/final_step.log" 2>/dev/null)
DIFF=$(grep '^TRIVIALGD_CORES' "$D/final_step.log" 2>/dev/null | grep -vc ' same=1')
PAIRS=$(wc -l < "$D/compare.jsonl" 2>/dev/null || echo 0)
echo "   $N realisable candidate(s), $M learned solution(s), $CALLS cores enumeration(s) ($DIFF where MARCO and Punch differ), $PAIRS of $((M * B)) comparisons"
if [[ $N -gt 0 && $M -gt 0 && $CALLS -gt 0 && $DIFF -eq 0 && $PAIRS -eq $((M * B)) ]]; then
    echo "SMOKE TEST PASSED: Section 6.3 pipeline ran end to end; MARCO and Punch gave the same cores"
elif [[ $N -gt 0 && $M -gt 0 && $CALLS -eq 0 && $PAIRS -eq $((M * B)) ]]; then
    echo "SMOKE TEST PASSED (the candidates' union was realisable here, so no cores were enumerated)"
else
    echo "SMOKE TEST: unexpected result, see $D"; exit 1
fi
