# Quickstart

This artifact reproduces the evaluation of the paper (Section 6 and Appendix C.3): the searches of
Algorithm 3 with both learners on the 55 benchmarks (11 case studies × 5 violation traces), the
baseline, the final step merge(filterPreferred), the comparisons (RQ1, RQ4, and RQ2 if you have the
tool of Buckworth et al.), the tables and the figure, and the guarantee adaptation from fixed
assumptions of Section 6.3.

```
artifact-tosem/
├── QUICKSTART.md         this file
├── SOURCES.md            where each specification comes from
├── THIRD_PARTY.md        the tools the Dockerfile fetches, with versions and licences
├── code/LICENSE.txt      our code's licence (MIT)
├── Dockerfile            builds every dependency from its official source
├── requirements.txt      Python packages, pinned
├── code/                 our implementation (spec_repair/, main/), its entry points (scripts/, tests/test_main/),
│   └── input-files/case-studies/spectra/case_study_3/   the 12 specifications and 60 violation traces (Arbiter: its assumption strengthened to G(a), Appendix C.1)
├── java/                 our Java classes for Spectra (compiled at build time)
├── experiments/          run scripts: smoke test, one search, baseline, final step, everything, comparisons, adapt,
│                         and Section 6.3 (run_fixed.sh, run_all_fixed.sh, fixed_targets.tsv, smoke_test_fixed.sh)
├── tables/               CSV builder, LaTeX row generator, figure
└── results/              the result CSVs of the paper's runs
```

## 1. Install

You need Docker (tested with Docker 29.10) and about 6 GB of disk; the image is about 2 GB.

```
docker build --platform linux/amd64 -t spec-repair-tosem .
```

The build compiles clingo, FastLAS and Spot from source. Measured: 26 min on an Apple M-series laptop,
where Docker builds the amd64 image under emulation; on an x86-64 machine it should be faster (not measured).
`--build-arg JOBS=<n>` sets the number of parallel compile jobs (default 4).

Without Docker: install the tools of `THIRD_PARTY.md` at the versions given, following the Dockerfile
step by step, then set `SPEC_REPAIR_TOOLS` (a directory with `spectra-cli/…/spectra-cli.jar`,
`spectra_toolbox.jar`, `bin/ILASP`, `bin/FastLAS-multi`), `SPEC_REPAIR_FASTLAS_BIN`, `SPEC_REPAIR_JVM`
(the `libjvm.so` of a Java 23+) and `SPEC_REPAIR_LTLFILT`, and `pip install -r requirements.txt`
for Python 3.10 (the paper's runs used 3.10.11). Two more requirements: Spot's Python bindings must be importable
(`python -c "import spot"`; every search imports them), and ILASP needs `libpython3.10.so.1.0` on the loader path
(it is linked against it; check with `ldd $SPEC_REPAIR_TOOLS/bin/ILASP`): build Python with `--enable-shared`, or
add its `lib/` to `LD_LIBRARY_PATH`. The scripts below then run as they are.

## 2. Smoke test (a few minutes)

```
docker run --platform linux/amd64 --rm spec-repair-tosem bash experiments/smoke_test.sh
```

It runs one small benchmark end to end with both learners: the searches on Minepump, trace 0, with
FastLAS and with ILASP; their final steps; the baseline; and the RQ1 comparisons. Expected output, ending with:

```
minepump t0 fastlas: rc=0 (finished) …s,       19 realisable candidate(s) in …
minepump t0 ilasp: rc=0 (finished) …s,       12 realisable candidate(s) in …
final step minepump_trace0_fastlas_ogis_smoke: rc=0,        1 learned solution(s)
final step minepump_trace0_ogis_smoke: rc=0,        1 learned solution(s)
baseline minepump t0: rc=0,        1 trivial solution(s) in …
   FastLAS spec_0.spectra vs trivial spec_0.spectra: A < G = -> left
   ILASP spec_0.spectra vs trivial spec_0.spectra: A < G = -> left
SMOKE TEST PASSED: with both learners, the learned solution is preferred to every trivial solution
```

The searches return 19 and 12 realisable candidates (the paper's *Found*), and the final step
merge(filterPreferred) turns each set into 1 learned solution. `A < G =` means the learned solution has strictly stronger assumptions than the trivial solution
and equivalent guarantees, so it is preferred (RQ1 class *success*). FastLAS breaks ties
nondeterministically, so the number of realisable candidates can differ by a few on other machines;
the verdicts should not. On Apple Silicon, Docker runs the amd64 image under emulation, several times
slower than natively. Measured for the FastLAS part alone: 207 s in the container on an Apple M-series
laptop; 62 s with the same tools installed natively.

## 3. The full evaluation

To keep the outputs, mount a directory over the output folder:

```
docker run --platform linux/amd64 --rm -it -v "$PWD/out:/opt/artifact/code/tests/test_files/out" \
    -v "$PWD/results:/opt/artifact/results" spec-repair-tosem bash
```

Inside the container:

```
bash experiments/run_all.sh 8           # every search 5 times, the baseline, the final step; 8 in parallel
python experiments/run_comparisons.py --jobs 8
python tables/build_csvs.py             # results/searches.csv, classes.csv, rq4.csv
python tables/paper_rows.py results > results/rows.tex
python tables/plot_times.py             # results/learner_times.pdf
```

`run_all.sh` runs the 110 searches (11 case studies × 5 traces × 2 learners) five times each, each
with the paper's 1 h limit, then the baseline for the 55 benchmarks and the final step on every
search that returned solutions. A single search: `experiments/run_search.sh <case study> <trace> <fastlas|ilasp>`; on any specification and trace: §7.
The settings (the 1 h limit, the FastLAS hypothesis cap, the caches, the Java heap) are in
`experiments/settings.sh`. A counter-strategy is expanded into at most 1000 counter-plays (the code's default,
`SPEC_REPAIR_MAX_COUNTER_TRACES`; reached only in guarantee adaptation, on Gyro, PCar and GenBuf). RQ3's cache-off
runs: `bash experiments/run_cacheoff.sh 8` (every search five times with both caches off, labelled `cacheoff1..5`),
or one search with `SPEC_REPAIR_SPECTRA_CACHE=0 SPEC_REPAIR_UC_CACHE=0 SPEC_REPAIR_RUN=cacheoff1 experiments/run_search.sh …`.

**Hardware and times of the paper's runs.** Each search ran alone on one dedicated core of an AMD
EPYC 7742 (Slurm, 48 GB memory limit, 40 GB Java heap). One round of the 110 searches took 14.2 h
of search time, 9 of them stopping at the 1 h limit (ColorSort and GenBuf with ILASP), so the five
rounds take about 71 core-hours. The baseline took 1.6 h on the 50 benchmarks where it finishes (ColorSort 0, 1,
3, 4 take 19–26 min each, the rest at most a few minutes) plus 1 h on each GenBuf trace, where it is stopped at the
limit (`BASELINE_SECONDS`), so about 6.6 h in all; the final step takes about 25 min per round. Searches need up to 48 GB of memory (ColorSort); most need under 2 GB.

**Comparisons** are exact (Spot, no time limit): an implication between two formula sets is checked
one formula at a time, skipping formulas both sets share; each check starts from the formulas with the
same original assumption and adds others only when a counterexample requires it. Most take seconds.

## 4. Tables and figure

| Paper | Generated by | From |
|---|---|---|
| tab:searches (Appendix C.3) | `tables/paper_rows.py` | `results/searches.csv`, `classes.csv`, `buckworth_times.csv` |
| tab:comparisons (Appendix C.3) | `tables/paper_rows.py` | `results/classes.csv`, `trivial_guarantees.csv` |
| tab:summary_fastlas, tab:summary_ilasp (Section 6.2) | `tables/paper_rows.py` | `classes.csv`, `searches.csv`, `rq4.csv` |
| fig:learner_times | `tables/plot_times.py` | `results/searches.csv` |
| 6.2 RQ3: memory peak, learning and realisability shares | `python results/posthoc_2026-12-10/rq3/rq3_from_extract.py results/posthoc_2026-12-10/rq3/perf_lines.tsv.gz out.tsv` | `perf_lines.tsv.gz` (the PERFMEM and PERFSUM lines of every run log); gives `results/rq3_resources.tsv` byte for byte |
| tab:guarantee_adaptation (Section 6.3) | `tables/fixed_rows.py` | `results/fixed_runs.csv`, `fixed_targets.csv` |
| tab:searches_ga (Appendix C.3) | `tables/fixed_trace_rows.py` | `results/fixed_runs.csv` |
| tab:comparisons_ga (Appendix C.3) | `tables/fixed_comparison_rows.py` (run from `tables/`) | `results/fixed_runs.csv`, `fixed_baseline.csv`, `fixed_guarantees.csv` |

`paper_rows.py` prints one block per table, headed `% <label>`. `results/` holds the CSVs of the paper's runs, so the
tables can be regenerated without rerunning anything: `python tables/paper_rows.py results` and
`python tables/fixed_rows.py results` (`results/README.md` gives the source of each file). Two columns of tab:searches,
the times of the tool of Buckworth et al., come from `results/buckworth_times.csv` (data only; without it they are `--`).

The classes of RQ1 and RQ2 (Section 6.1.4) are computed by `tables/classify.py`: the first that
holds of *success*, *better or equivalent*, *overshoot*, *failure*; `--` means no comparison, because
one side returned no specification.

## 5. RQ2 needs the tool of Buckworth et al.

RQ2 compares our solutions with those of Buckworth et al. (FormaliSE 2023). Their tool and its
outputs are **not** part of this artifact. With their outputs in
`DIR/<case study>_<trace>_<FastLAS|ILASP>[_<run>]/final.spectra`, run
`python experiments/run_comparisons.py --buckworth DIR`; the RQ2 columns are then filled like RQ1's.
Their tool can write `final.spectra` after its own learning timeout, without checking it; such an answer counts as
unfinished, like a run stopped at the hour, and is left out (put the tool's console output in the answer's directory
as `*.log`, where "Timeout after" marks it, or create a file `UNFINISHED` there). The paper's Φ_b then keeps only the
answers that are solutions of our problem (realisable, admitting the trace, assumptions and guarantees no weaker
than the original's: `code/scripts/compare_prior_work.py`); the RQ2 classes of `results/classes.csv` are computed
against those.

## 6. Section 6.3: guarantee adaptation from fixed assumptions

Section 6.3 holds the assumptions fixed and adapts only the guarantees: for a target (start, case study,
trace, learner) in `experiments/fixed_targets.tsv`, the intermediate specification is `<A_fixed, G>`, the
assumptions of the specification the run starts from and the original guarantees, and the search runs only the
guarantee loop of Algorithm 3 from there (`code/scripts/run_fixed_assumptions.py`). The learned solutions are
compared with the baseline the run started from, on guarantees only, with the classes of Section 6.1.4
(`experiments/compare_fixed.py`).

```
bash experiments/run_baseline.sh gyro 0                 # the trivial solutions of the trace, if not made yet
bash experiments/run_fixed.sh gyro 0 fastlas            # trivial start: the first trivial solution's assumptions
bash experiments/run_all_fixed.sh 4                     # every target, five times, 4 in parallel
bash experiments/smoke_test_fixed.sh                    # PCar trace 0 end to end in about 10 minutes
```

Each target writes `code/tests/test_files/out/fixed_assumptions/<kind>_<case>_<trace>_<learner>_<run>/` and one
line of `code/tests/test_files/out/fixed.tsv` (search time and exit code, realisable candidates, learned
solutions, class).

- **Trivial start** (46 targets): runs from this artifact alone; it needs the trace's baseline
  (`run_baseline.sh`), and is compared with every trivial solution of the trace (RQ1).
- **Buckworth start** (11 targets): starts from the assumptions of Buckworth et al.'s answer, which this artifact
  does not include (see section 5 of this guide). Give their answer for the target, and the answers to compare with:
  `bash experiments/run_fixed.sh gyro 0 fastlas --theirs DIR/gyro_0_FastLAS/final.spectra DIR/gyro_0_FastLAS*/final.spectra`.
  The paper starts from their first run's answer and compares with every distinct answer of theirs over their five
  runs that is a solution of our problem (Phi_b, as in RQ2), but only with those whose assumptions are equivalent to the
  start's: the learned solutions keep the start's assumptions, so only their guarantees are compared
  (`compare_fixed.py` reports and leaves out the others). `run_all_fixed.sh` runs these targets when `BUCKWORTH_DIR`
  is set (the layout of section 5 of this guide).
- **The final step's cores** come from MARCO (`SPEC_REPAIR_TRIVIALGD_CORES=marco`,
  `code/spec_repair/diagnosis/all_unrealisable_cores.py`), as in the paper's Section 6.3 runs. Elsewhere the final
  step and the baseline use Spectra's Punch algorithm, the default (`punch`). On the unions of the 6.3 merges, Punch
  can miss cores, and then removing guarantees until realisable adds solutions that remove strictly more
  guarantees than one of MARCO's: in 6 of the 25 run-1 merges it finished, MARCO's learned solutions were exactly
  the maximal ones of Punch's (in the other 19, the same cores and solutions); on 17 others it had not finished
  after more than a day. `FIXED_MERGE_CORES=compare` runs both and reports whether they agree.
- **Arbiter** (10 trivial-start targets, traces 0–4 with both learners; `results/arbiter63/`): with ILASP every search
  merges its 40 preferred solutions into 234 and is a failure. With FastLAS the searches found and filtered their
  solutions (Found and Preferred in Tables 4 and 12), but no merge finished: MARCO had not completed the core
  enumeration of any FastLAS union after more than 40 hours. Merged carries a dagger in Tables 4, 12 and 13, and
  `fixed_runs.csv` leaves it empty. The class of each run is still decided exactly, from the union and the trivial
  solutions, without the merge (`results/arbiter63/classes/`): 13 of the 25 runs are a success and 12 a failure, and a
  search whose runs differ is reported in the class of its best run, so every trace is a success with FastLAS. The merge is the final step above and needs no search: to run or
  rerun one, `SPEC_REPAIR_TRIVIALGD_CORES=marco python -u scripts/filter_then_merge.py <search output directory>` from
  `code/`, as `run_fixed.sh` does. There is no resume in this version: a stopped final step starts again from the search's
  final specifications (filtering, then the merge).

## 7. Regenerating the traces (optional)

The 55 traces are included. To regenerate them, build `java/executor` (SpectraSynthesizer/spectra-executor
at 4643fe6 with `java/executor/controller.patch`) into `code/easy-downloads/spectra-executor.jar`
and run `python code/scripts/generate_case_study_3.py --traces 5 --compliant-steps 5 --attempts 25 --max-targets 1`.
Regenerated traces can differ from the included ones; the generator is not deterministic.

## 8. Your own specification

`experiments/adapt.sh` runs the search and the final step on any Spectra specification and violation trace,
with the paper's settings and 1 h limit:

```
docker run --platform linux/amd64 --rm -v "$PWD/mine:/mine" spec-repair-tosem \
    bash experiments/adapt.sh --spec /mine/S.spectra --trace /mine/T.txt --learner fastlas --out /mine/out
```

The trace is a list of `holds_at`/`not_holds_at` facts, in the format of the traces in
`code/input-files/case-studies/spectra/case_study_3/`. The learned solutions are written to
`out/preferred_merged_specs/`, the search's realisable candidates to `out/final_specs/`, and the logs to `out/`.
