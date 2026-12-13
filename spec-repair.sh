#!/bin/bash
# Adapt a Spectra specification to a violation trace with our method (Algorithm 3), outside the paper's
# evaluation: the search, then the final step merge(filterPreferred), each with its own time limit.
#
#   ./spec-repair.sh SPEC.spectra TRACE.txt [-o DIR] [-l fastlas|ilasp] [--search-time S] [--merge-time S] [--log]
#
# With Docker, it runs in the image of QUICKSTART.md §1 (spec-repair-tosem). With the tools installed
# (QUICKSTART.md §9), it runs directly. See USAGE.md.
set -u

usage() {
    cat >&2 <<'EOF'
usage: spec-repair.sh SPEC.spectra TRACE.txt [options]

  -o, --out DIR          output folder (default: ./<spec>_<trace>_out)
  -l, --learner NAME     fastlas (default) or ilasp
  --search-time SECONDS  time limit of the search, 0 for none (default: 600)
  --merge-time SECONDS   time limit of the final step merge(filterPreferred), 0 for none (default: 600)
  --log                  keep the logs of how the solutions were found, in DIR/logs/
  -h, --help             this message

The learned specifications are written to DIR/solutions/, and a summary to DIR/summary.txt.
EOF
}

SPEC="" TRACE="" DEST="" LEARNER=fastlas SEARCH_TIME=600 MERGE_TIME=600 LOG=0
while [[ $# -gt 0 ]]; do
    case $1 in
        -o|--out) DEST=${2:-}; shift ;;
        -l|--learner) LEARNER=${2:-}; shift ;;
        --search-time) SEARCH_TIME=${2:-}; shift ;;
        --merge-time) MERGE_TIME=${2:-}; shift ;;
        --log) LOG=1 ;;
        -h|--help) usage; exit 0 ;;
        -*) echo "unknown option $1" >&2; usage; exit 2 ;;
        *) if [[ -z "$SPEC" ]]; then SPEC=$1; elif [[ -z "$TRACE" ]]; then TRACE=$1;
           else echo "unexpected argument $1" >&2; usage; exit 2; fi ;;
    esac
    shift
done
[[ -f "$SPEC" ]] || { echo "no specification file: '$SPEC'" >&2; usage; exit 2; }
[[ -f "$TRACE" ]] || { echo "no trace file: '$TRACE'" >&2; usage; exit 2; }
[[ "$LEARNER" =~ ^(fastlas|ilasp)$ ]] || { echo "the learner is fastlas or ilasp, not '$LEARNER'" >&2; exit 2; }
# A limit of 0 turns timeout off.
[[ "$SEARCH_TIME" =~ ^[0-9]+$ && "$MERGE_TIME" =~ ^[0-9]+$ ]] || {
    echo "time limits are whole seconds, 0 for none" >&2; exit 2; }
[[ -n "$DEST" ]] || DEST="./$(basename "${SPEC%.*}")_$(basename "${TRACE%.*}")_out"
mkdir -p "$DEST" || exit 2
DEST=$(cd "$DEST" && pwd)
SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"

# --- On the host: run this script again inside the Docker image, with the output folder mounted. ---
if [[ ! -d /opt/artifact/code && -z "${SPEC_REPAIR_TOOLS:-}" ]]; then
    IMAGE=${SPEC_REPAIR_IMAGE:-spec-repair-tosem}
    command -v docker >/dev/null || { echo "needs Docker (QUICKSTART.md §0), or the tools installed (§9)" >&2; exit 2; }
    docker image inspect "$IMAGE" >/dev/null 2>&1 || {
        echo "no Docker image '$IMAGE': build it first (QUICKSTART.md §1)" >&2; exit 2; }
    mkdir -p "$DEST/.input"
    cp "$SPEC" "$DEST/.input/$(basename "$SPEC")" && cp "$TRACE" "$DEST/.input/$(basename "$TRACE")" || exit 2
    FLAGS=(-l "$LEARNER" --search-time "$SEARCH_TIME" --merge-time "$MERGE_TIME")
    [[ $LOG == 1 ]] && FLAGS+=(--log)
    docker run --platform linux/amd64 --rm -e SPEC_REPAIR_SOLO_INPUT=/work/.input \
        ${SPEC_REPAIR_JVM_HEAP:+-e SPEC_REPAIR_JVM_HEAP=$SPEC_REPAIR_JVM_HEAP} \
        -v "$DEST:/work" -v "$SELF:/opt/spec-repair.sh:ro" "$IMAGE" \
        bash /opt/spec-repair.sh "/work/.input/$(basename "$SPEC")" "/work/.input/$(basename "$TRACE")" \
        -o /work "${FLAGS[@]}"
    exit $?
fi

# --- Inside the image, or with the tools installed. ---
ART=/opt/artifact
[[ -d $ART/code ]] || ART=$(dirname "$SELF")
source "$ART/experiments/settings.sh"
SPEC=$(cd "$(dirname "$SPEC")" && pwd)/$(basename "$SPEC")
TRACE=$(cd "$(dirname "$TRACE")" && pwd)/$(basename "$TRACE")
WORK="$DEST/logs"
rm -rf "$WORK" "$DEST/solutions" "$DEST/summary.txt"
mkdir -p "$WORK"

# 1. The search, stopped at its limit. A search stopped early keeps the solutions it found.
START=$(date +%s)
MARK="spec_repair_search_$$_$(date +%s%N)"
(cd "$CODE" && SPEC_REPAIR_SEARCH_MARK=$MARK timeout --signal=TERM --kill-after=60 "$SEARCH_TIME" \
    python -u scripts/adapt.py "$SPEC" "$TRACE" "$LEARNER" "$WORK" > "$WORK/search.log" 2>&1 < /dev/null)
RC=$?
# FastLAS runs in its own session, out of reach of timeout's signal (see experiments/run_search.sh).
for p in /proc/[0-9]*; do
    grep -qsxz "SPEC_REPAIR_SEARCH_MARK=$MARK" "$p/environ" 2>/dev/null && kill -KILL "${p#/proc/}" 2>/dev/null
done
SEARCH_SECS=$(( $(date +%s) - START ))
N=$(ls "$WORK/final_specs" 2>/dev/null | wc -l | tr -d ' ')
FAILED=0
if [[ $RC == 1 ]] && grep -q "^Traceback" "$WORK/search.log" 2>/dev/null; then
    FAILED=1
    SEARCH_WHAT="failed: $(grep -E "^[A-Za-z_.]*(Exception|Error)" "$WORK/search.log" | tail -1 | cut -c1-300)"
else case $RC in
    0|1) SEARCH_WHAT="finished" ;;
    124|137) if [[ $SEARCH_TIME -gt 0 ]]; then SEARCH_WHAT="stopped at the ${SEARCH_TIME} s limit"
             else FAILED=1; SEARCH_WHAT="killed (rc=$RC), possibly out of memory"; fi ;;
    *) FAILED=1; SEARCH_WHAT="failed (rc=$RC)" ;;
esac; fi
echo "search: $SEARCH_WHAT after ${SEARCH_SECS} s, $N realisable candidate(s)"

# 2. The final step, stopped at its limit. Its result goes to merged.tmp and is moved only when complete.
RESULT="" MERGE_WHAT="not run"
if [[ $N -gt 0 ]]; then
    START=$(date +%s)
    (cd "$CODE" && timeout --signal=TERM --kill-after=30 "$MERGE_TIME" \
        python -u scripts/filter_then_merge.py "$WORK" --out "$WORK/merged.tmp" > "$WORK/final_step.log" 2>&1 < /dev/null)
    MRC=$?
    MERGE_SECS=$(( $(date +%s) - START ))
    if [[ $MRC == 0 ]]; then
        mv "$WORK/merged.tmp" "$WORK/preferred_merged_specs"
        RESULT="$WORK/preferred_merged_specs"
        MERGE_WHAT="finished after ${MERGE_SECS} s"
    else
        if [[ ($MRC == 124 || $MRC == 137) && $MERGE_TIME -gt 0 ]]; then MERGE_WHAT="stopped at the ${MERGE_TIME} s limit"
        else FAILED=1; MERGE_WHAT="failed (rc=$MRC)"; fi
        # filterPreferred writes preferred_specs/ before the merge starts, and logs this line once it is written.
        if grep -q "core minimisation in trivialGD" "$WORK/final_step.log" 2>/dev/null; then
            RESULT="$WORK/preferred_specs"
        else
            RESULT="$WORK/final_specs"
        fi
    fi
    echo "final step: $MERGE_WHAT"
fi

# 3. The solutions and the summary.
if [[ -n "$RESULT" ]]; then
    mkdir -p "$DEST/solutions"
    i=0
    while IFS= read -r f; do
        cp "$f" "$DEST/solutions/spec_$i.spectra"; i=$((i + 1))
    done < <(ls "$RESULT"/*.spectra 2>/dev/null | sort -V)
fi
NSOL=$(ls "$DEST/solutions" 2>/dev/null | wc -l | tr -d ' ')
case $RESULT in
    */preferred_merged_specs) KIND="the learned solutions, merge(filterPreferred) of the realisable candidates" ;;
    */preferred_specs) KIND="filterPreferred of the realisable candidates, NOT merged (the final step did not finish)" ;;
    */final_specs) KIND="the realisable candidates of the search, NOT filtered or merged (the final step did not finish)" ;;
    *) KIND="none, the search found no realisable candidate" ;;
esac
{
    echo "specification  $(basename "$SPEC")"
    echo "trace          $(basename "$TRACE")"
    echo "learner        $LEARNER"
    echo "search         $SEARCH_WHAT after ${SEARCH_SECS} s, $N realisable candidate(s)"
    echo "final step     $MERGE_WHAT"
    echo "solutions/     $NSOL specification(s): $KIND"
} > "$DEST/summary.txt"
tail -1 "$DEST/summary.txt"

# A failed run keeps its logs whatever --log says.
if [[ $LOG == 0 && $FAILED == 0 ]]; then rm -rf "$WORK"; else rm -rf "$WORK/merged.tmp"; fi
[[ $FAILED == 1 ]] && echo "the logs are in $DEST/logs/ (search.log, final_step.log)" >&2
[[ -n "${SPEC_REPAIR_SOLO_INPUT:-}" ]] && rm -rf "$SPEC_REPAIR_SOLO_INPUT"
[[ $NSOL -gt 0 ]]
