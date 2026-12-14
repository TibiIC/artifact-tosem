#!/bin/bash
# The paper's evaluation in one command, in the Docker image of QUICKSTART.md §1, with the settings of
# experiments.conf (the paper's by default).
#
#   ./evaluate.sh [EXPERIMENT ...] [-c FILE]
#
# With no EXPERIMENT, it runs those of the settings file. See QUICKSTART.md §3.
set -u

usage() {
    cat >&2 <<'EOF'
usage: evaluate.sh [EXPERIMENT ...] [-c FILE]

  EXPERIMENT     smoke, smoke-6.3, 6.2, cacheoff, 6.3 or tables (default: EXPERIMENTS of the settings file)
  -c FILE        the settings file (default: experiments.conf next to this script)
  -h, --help     this message

The settings file says what runs, where the results go, and with which time limits; its comments explain each one.
EOF
}

SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
CONF="$(dirname "$SELF")/experiments.conf" ARGS=()
while [[ $# -gt 0 ]]; do
    case $1 in
        -c|--config) CONF=${2:-}; shift ;;
        -h|--help) usage; exit 0 ;;
        -*) echo "unknown option $1" >&2; usage; exit 2 ;;
        *) ARGS+=("$1") ;;
    esac
    shift
done
[[ -f "$CONF" ]] || { echo "no settings file '$CONF'" >&2; exit 2; }
CONF=$(cd "$(dirname "$CONF")" && pwd)/$(basename "$CONF")
BASELINE_SECONDS="" BUCKWORTH_DIR=""
source "$CONF" || exit 2
# Inside the image, the output folder and Buckworth et al.'s answers are where the host run mounted them.
OUTPUT=${EVAL_OUTPUT:-$OUTPUT}
BUCKWORTH_DIR=${EVAL_BUCKWORTH-$BUCKWORTH_DIR}
[[ ${#ARGS[@]} -gt 0 ]] && EXPERIMENTS="${ARGS[*]}"
for e in $EXPERIMENTS; do
    [[ "$e" =~ ^(smoke|smoke-6\.3|6\.2|cacheoff|6\.3|tables)$ ]] || { echo "unknown experiment '$e'" >&2; usage; exit 2; }
done
for v in JOBS ROUNDS SEARCH_SECONDS FIXED_MERGE_SECONDS ${BASELINE_SECONDS:+BASELINE_SECONDS}; do
    [[ "${!v}" =~ ^[0-9]+$ ]] || { echo "$v is a whole number, not '${!v}'" >&2; exit 2; }
done
[[ $JOBS -ge 1 && $ROUNDS -ge 1 ]] || { echo "JOBS and ROUNDS are at least 1" >&2; exit 2; }
[[ -z "$BUCKWORTH_DIR" || -d "$BUCKWORTH_DIR" ]] || { echo "no directory BUCKWORTH_DIR='$BUCKWORTH_DIR'" >&2; exit 2; }

# --- On the host: run this script again inside the Docker image, with OUTPUT mounted. ---
if [[ ! -d /opt/artifact/code && -z "${SPEC_REPAIR_TOOLS:-}" ]]; then
    IMAGE=${SPEC_REPAIR_IMAGE:-spec-repair-tosem}
    command -v docker >/dev/null || { echo "needs Docker (QUICKSTART.md §0), or the tools installed (§9)" >&2; exit 2; }
    docker info >/dev/null 2>&1 || { echo "Docker is not running: start it, then run this again" >&2; exit 2; }
    docker image inspect "$IMAGE" >/dev/null 2>&1 || {
        echo "no Docker image '$IMAGE': build it first (QUICKSTART.md §1)" >&2; exit 2; }
    # OUTPUT is relative to the folder this command runs from.
    mkdir -p "$OUTPUT" || exit 2
    DEST=$(cd "$OUTPUT" && pwd)
    cp "$CONF" "$DEST/experiments.conf.run" || exit 2
    MOUNTS=(-v "$DEST:/work" -v "$SELF:/opt/evaluate.sh:ro")
    [[ -n "$BUCKWORTH_DIR" ]] && MOUNTS+=(-v "$(cd "$BUCKWORTH_DIR" && pwd):/buckworth:ro")
    docker run --platform linux/amd64 --rm "${MOUNTS[@]}" \
        -e EVAL_OUTPUT=/work -e EVAL_BUCKWORTH=${BUCKWORTH_DIR:+/buckworth} "$IMAGE" \
        bash /opt/evaluate.sh $EXPERIMENTS -c /work/experiments.conf.run
    RC=$?
    mv "$DEST/experiments.conf.run" "$DEST/experiments.conf"
    exit $RC
fi

# --- Inside the image: the artifact's results/ and output folder are links into OUTPUT. ---
ART=/opt/artifact
if [[ -d $ART/code ]]; then
    mkdir -p "$OUTPUT" || exit 2
    DEST=$(cd "$OUTPUT" && pwd)
    [[ -d "$DEST/results" ]] || cp -r "$ART/results" "$DEST/results"
    mkdir -p "$DEST/out" "$DEST/tables"
    rm -rf "$ART/results" "$ART/code/tests/test_files/out"
    mkdir -p "$ART/code/tests/test_files"
    ln -s "$DEST/results" "$ART/results" && ln -s "$DEST/out" "$ART/code/tests/test_files/out" || {
        echo "cannot link the output folder into the image" >&2; exit 2; }
    TABLES=$DEST/tables
else
    # With the tools installed (QUICKSTART.md §9): the artifact's own results/ and output folder.
    ART=$(dirname "$SELF")
    TABLES=$ART/tables/out
    mkdir -p "$TABLES"
    echo "without Docker, the outputs go to $ART/code/tests/test_files/out/, $ART/results/ and $TABLES/" >&2
fi
cd "$ART" || exit 2

export CASES TRACES LEARNERS ROUNDS SEARCH_SECONDS FIXED_MERGE_SECONDS BUCKWORTH_DIR
export SPEC_REPAIR_JVM_HEAP=$JVM_HEAP
# Empty: the paper's limits (2 h, and 1 h on GenBuf).
[[ -n "$BASELINE_SECONDS" ]] && export BASELINE_SECONDS
# The CSV builders and the comparisons read the runs of this round count.
RUNS=$(seq -s, -f 'run%g' 1 "$ROUNDS")

ALL_CASES="amba arbiter colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated"
norm() { tr ' ' '\n' <<< "$*" | grep . | sort | tr '\n' ' '; }
FULL=0
[[ $(norm $CASES) == $(norm $ALL_CASES) && $(norm $TRACES) == $(norm 0 1 2 3 4) &&
   $(norm $LEARNERS) == $(norm fastlas ilasp) ]] && FULL=1

tables62() {
    python tables/paper_rows.py results > "$TABLES/tables_6.2.tex" &&
    python tables/plot_times.py results/searches.csv "$TABLES/learner_times.pdf" &&
    echo "Section 6.2: $TABLES/tables_6.2.tex (Tables 2, 3, 10, 11), $TABLES/learner_times.pdf (Figure 3)"
}
tables63() {
    { python tables/fixed_rows.py results &&
      python tables/fixed_trace_rows.py results &&
      python tables/fixed_comparison_rows.py results; } > "$TABLES/tables_6.3.tex" &&
    echo "Section 6.3: $TABLES/tables_6.3.tex (Tables 4, 12, 13), from results/fixed_*.csv"
}

RC=0
for e in $EXPERIMENTS; do
    echo "===== $e"
    case $e in
        smoke) bash experiments/smoke_test.sh ;;
        smoke-6.3) bash experiments/smoke_test_fixed.sh ;;
        6.2)
            bash experiments/run_all.sh "$JOBS" &&
            SPEC_REPAIR_RUNS=$RUNS python experiments/run_comparisons.py --jobs "$JOBS" \
                ${BUCKWORTH_DIR:+--buckworth "$BUCKWORTH_DIR"} &&
            SPEC_REPAIR_RUNS=$RUNS python tables/build_csvs.py &&
            if [[ $FULL == 1 ]]; then tables62
            else echo "Section 6.2 on part of the benchmarks: the CSVs are in results/, the tables need all of them"; fi ;;
        cacheoff) bash experiments/run_cacheoff.sh "$JOBS" ;;
        6.3) bash experiments/run_all_fixed.sh "$JOBS" &&
            echo "Section 6.3: one line per target and run in out/fixed.tsv" ;;
        tables) tables62 && tables63 ;;
    esac || { RC=1; echo "===== $e failed" >&2; }
done
exit $RC
