# The settings of the paper's runs (the code of the paper's runs is 544f783; this artifact's code adds
# evaluation scripts and adapt.py, keeps only the paper's final step, and names output directories by run).
# Sourced by the other scripts; override any of them in the environment.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export ARTIFACT="$(dirname "$HERE")"
export CODE="$ARTIFACT/code"
export PYTHONPATH="$CODE${PYTHONPATH:+:$PYTHONPATH}"
export SPEC_REPAIR_SEARCH=ogis                     # Algorithm 3 (OGIS)
export SPEC_REPAIR_FASTLAS_NATIVE_MULTI=0          # FastLAS: the penalty-and-exclusion loop ...
export SPEC_REPAIR_FASTLAS_RUNS=10                 # ... with at most 10 hypotheses per learning task
export SPEC_REPAIR_LEARNER_TIMEOUT=7200
export SPEC_REPAIR_SPECTRA_CACHE="${SPEC_REPAIR_SPECTRA_CACHE:-1}"   # cache of realisability verdicts (RQ3 compares with 0)
export SPEC_REPAIR_UC_CACHE="${SPEC_REPAIR_UC_CACHE:-1}"             # cache of unrealisable cores    (RQ3 compares with 0)
export SPEC_REPAIR_MINIMISE_CORES=1
export SPEC_REPAIR_JVM_HEAP="${SPEC_REPAIR_JVM_HEAP:-40g}"   # the paper's runs: 40g heap in a 48 GB job
export SPEC_REPAIR_RUN="${SPEC_REPAIR_RUN:-run1}"     # run label in search output directory names
export BASELINE_RUN="${BASELINE_RUN:-baseline}"       # run label of the baseline output directory
export SEARCH_SECONDS="${SEARCH_SECONDS:-3600}"    # the 1 h limit per search
OUT="$CODE/tests/test_files/out"
