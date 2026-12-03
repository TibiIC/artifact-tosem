#!/bin/bash
# The last line of Algorithm 3, merge(filterPreferred(...)), on the realisable candidates of one search.
#   experiments/run_final_step.sh <search output directory>
# Writes <dir>/preferred_specs/ (filterPreferred) and <dir>/preferred_merged_specs/ (the learned solutions).
# No time limit: the final step runs to completion.
source "$(dirname "$0")/settings.sh"
D="$(cd "$1" && pwd)"
[[ -d "$D/final_specs" ]] || { echo "no final_specs in $D" >&2; exit 2; }
cd "$CODE"
python -u scripts/filter_then_merge.py "$D" > "$D/final_step.log" 2>&1
RC=$?
echo "final step $(basename "$D"): rc=$RC, $(ls "$D/preferred_merged_specs" 2>/dev/null | wc -l) learned solution(s)"
