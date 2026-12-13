# Quickstart

This artifact reproduces the evaluation results of the paper (Section 6 and Appendix C.3): the searches of Algorithm 3 with
both learners on the 60 benchmarks (12 case studies × 5 violation traces), the baseline, the comparisons (RQ1,
RQ4, and RQ2 if you have the tool of Buckworth et al.), the tables and the figure, and the guarantee adaptation from
fixed assumptions of Section 6.3. To use the tool on your own specification, see [USAGE.md](USAGE.md).

**Terms used below**

- *Search*: Algorithm 3 on one specification, trace and learner (FastLAS or ILASP). The code calls it OGIS
  (oracle-guided inductive synthesis), so output folders are named `…_ogis_<run>`.
- *Found*, *Preferred*, *Merged*: the realisable candidates a search finds, those left after filterPreferred, and the
  learned solutions after the final step, merge(filterPreferred), which merges them.
- *Baseline*: the trivial degradation of the paper, which removes formulas until the specification is realisable. Its
  outputs are the *trivial solutions*.
- *Run labels*: `run1` … `run5` are the five runs of every search, `smoke` the smoke test, `cacheoff1` … `cacheoff5`
  the runs with the caches off (RQ3).

**Code blocks.** A block headed *Run on your machine* holds commands you type in a terminal on your machine. A block
headed *Run in the container* holds commands you type in the shell that the `docker run … bash` of [§3](#3-the-full-evaluation) opens.
A block headed *Output* shows what a command prints; you do not type it.

```text
artifact-tosem/
├── QUICKSTART.md         this file
├── USAGE.md              using the tool on your own specification and trace
├── spec-repair.sh        the script USAGE.md describes
├── SOURCES.md            where each specification comes from
├── THIRD_PARTY.md        the tools the Dockerfile fetches, with versions and licences
├── Dockerfile            builds every dependency from its official source
├── requirements.txt      dependencies (Python packages, etc.)
├── code/                 our implementation (spec_repair/, main/), its entry points (scripts/, tests/test_main/)
│   ├── LICENSE.txt       our code's licence (MIT)
│   └── case-studies/     the 12 specifications and 60 violation traces
├── java/                 our Java classes for Spectra (compiled at build time)
├── experiments/          run scripts
├── tables/               CSV & figure builders
└── results/              the result files of the paper's runs
```

## 0. Prerequisites

- **Docker** (tested with Docker 29.10) and about 6 GB of disk. The image is about 2 GB.
- **Build time.** The build compiles clingo, FastLAS and Spot from source. It took 26 min on an Apple M-series
  laptop, where Docker builds the amd64 image under emulation. On an x86-64 machine it should be faster (not measured).
- **Memory.** A search needs under 2 GB in most cases, and up to 48 GB on the largest ones (ColorSort in Section 6.2,
  Arbiter with ILASP in Section 6.3).
- **To run without Docker**, see [§9](#9-without-docker).

## 1. Install

Run on your machine:

```sh
docker build --platform linux/amd64 -t spec-repair-tosem .
```

`--build-arg JOBS=<n>` sets the number of parallel compile jobs (default 4).

## 2. Smoke test (a few minutes)

Run on your machine:

```sh
docker run --platform linux/amd64 --rm spec-repair-tosem bash experiments/smoke_test.sh
```

It runs one case study end to end with both learners: the searches on Minepump, trace 0, with FastLAS and with
ILASP, their final steps, the baseline, and the RQ1 comparisons.

Output:

```text
== 1/5 search: minepump trace 0, FastLAS
minepump t0 fastlas: rc=0 (finished) …s, 19 realisable candidate(s) in /opt/artifact/code/tests/test_files/out/case_study_3/minepump_trace0_fastlas_ogis_smoke
== 2/5 search: minepump trace 0, ILASP
minepump t0 ilasp: rc=0 (finished) …s, 12 realisable candidate(s) in /opt/artifact/code/tests/test_files/out/case_study_3/minepump_trace0_ogis_smoke
== 3/5 final step: merge(filterPreferred)
final step minepump_trace0_fastlas_ogis_smoke: rc=0, 1 learned solution(s)
final step minepump_trace0_ogis_smoke: rc=0, 1 learned solution(s)
== 4/5 baseline: trivial solutions
baseline minepump t0: rc=0, 1 trivial solution(s) in /opt/artifact/code/tests/test_files/out/trivial_solutions/smoke/all/minepump_trace0
== 5/5 RQ1: each learned solution vs each trivial solution
   FastLAS spec_0.spectra vs trivial spec_0.spectra: A < G = -> left
   ILASP spec_0.spectra vs trivial spec_0.spectra: A < G = -> left
== done in … s
SMOKE TEST PASSED: with both learners, the learned solution is preferred to every trivial solution
```

The searches find 19 and 12 realisable candidates, and the final step turns each set into 1 learned solution.
`A < G =` means the learned solution has strictly stronger assumptions than the trivial solution and equivalent
guarantees, so it is preferred (RQ1 class *success*). FastLAS breaks ties nondeterministically, so the number of
candidates can differ by a few on other machines. The verdicts should not differ.

## 3. The full evaluation

Run on your machine:

```sh
docker run --platform linux/amd64 --rm -it \
    -v "$PWD/out:/opt/artifact/code/tests/test_files/out" \
    -v spec-repair-results:/opt/artifact/results \
    spec-repair-tosem bash
```

This opens a shell in the container, where you type the commands of the next block. The searches write to `out/` on
your machine. `spec-repair-results` is a Docker volume, which Docker fills with the
paper's `results/` the first time. The runs overwrite there only the CSVs they regenerate, and the table scripts
still find the files they do not regenerate, such as `buckworth_times.csv`. The volume keeps your results between
containers.

Run in the container:

```sh
bash experiments/run_all.sh 8           # every search 5 times, the baseline, the final step; 8 in parallel
python experiments/run_comparisons.py --jobs 8
python tables/build_csvs.py             # results/searches.csv, classes.csv, rq4.csv
python tables/paper_rows.py results > results/rows.tex
python tables/plot_times.py             # results/learner_times.pdf
```

- `run_all.sh` runs the 120 searches (12 specifications × 5 traces × 2 learners) five times each, with the paper's
  1 h limit, then the baseline on the 60 case studies and the final step on every search that found solutions.
- Choose the number of parallel jobs by memory. Each search may use up to 48 GB on ColorSort (40 GB Java heap).
- One search: `experiments/run_search.sh <case study> <trace> <fastlas|ilasp>`.
- The settings (the 1 h limit, the FastLAS hypothesis cap, the caches, the Java heap) are in `experiments/settings.sh`.
- RQ3's runs with both caches off: `bash experiments/run_cacheoff.sh 8`.

The comparisons are exact (Spot, no time limit), and most take seconds.

## 4. Tables and figure

`results/` holds the files of the paper's runs, so every table can be regenerated without rerunning anything. Run the
scripts in the container of [§3](#3-the-full-evaluation), or run one in a fresh container from your machine, e.g.

```sh
docker run --platform linux/amd64 --rm spec-repair-tosem python tables/fixed_rows.py results
```

| Paper | Generated by | From |
|---|---|---|
| Tables 2 and 3 (tab:summary_fastlas, tab:summary_ilasp), Section 6.2 | `tables/paper_rows.py results` | `searches.csv`, `classes.csv`, `rq4.csv` |
| Table 4 (tab:guarantee_adaptation), Section 6.3 | `tables/fixed_rows.py results` | `fixed_runs.csv`, `fixed_targets.csv` |
| Table 10 (tab:searches), Appendix C.3 | `tables/paper_rows.py results` | `searches.csv`, `classes.csv`, `buckworth_times.csv` |
| Table 11 (tab:comparisons), Appendix C.3 | `tables/paper_rows.py results` | `classes.csv`, `posthoc_2026-12-10/table11/*.tsv` |
| Table 12 (tab:searches_ga), Appendix C.3 | `tables/fixed_trace_rows.py results` | `fixed_runs.csv` |
| Table 13 (tab:comparisons_ga), Appendix C.3 | `tables/fixed_comparison_rows.py results` | `fixed_runs.csv`, `fixed_baseline.csv`, `fixed_guarantees.csv` |
| Figure 3 (fig:learner_times) | `tables/plot_times.py` | `searches.csv` |

All files are in `results/`. `paper_rows.py` prints one block per table, headed `% <label>`. The two columns of
Table 10 with the times of Buckworth et al.'s tool come from `buckworth_times.csv` (data only; without it they are
`--`). `results/README.md` gives the source of each file.

The memory peaks and the shares of learning and realisability checks in Section 6.2 (RQ3) come from the log lines
in `results/posthoc_2026-12-10/rq3/perf_lines.tsv.gz`. This gives `results/rq3_resources.tsv` byte for byte.

Run in the container:

```sh
python results/posthoc_2026-12-10/rq3/rq3_from_extract.py results/posthoc_2026-12-10/rq3/perf_lines.tsv.gz out.tsv
```

The classes of RQ1 and RQ2 (Section 6.1.4) are computed by `tables/classify.py`: *success* or else *better or
equivalent* when one holds, and otherwise *overshoot*, *failure*, or both. `--` means no comparison, because one
side returned no specification.

## 5. RQ2 needs the tool of Buckworth et al.

RQ2 compares our solutions with those of Buckworth et al. (SEAMS 2023). Their tool and its outputs are **not** part
of this artifact. With their outputs in `DIR/<case study>_<trace>_<FastLAS|ILASP>[_<run>]/final.spectra`, run
`python experiments/run_comparisons.py --buckworth DIR`, and the RQ2 columns are filled like RQ1's.

- Their tool can write `final.spectra` after its own learning timeout, without checking it. Such an answer counts as
  unfinished, like a run stopped at the hour, and is left out. Put the tool's console output in the answer's
  directory as `*.log`, where "Timeout after" marks it, or create a file `UNFINISHED` there.
- The paper's Φ_b keeps only the answers that are solutions of our problem: realisable, admitting the trace, with
  assumptions and guarantees no weaker than the original's (`code/scripts/compare_prior_work.py`). The RQ2 classes of
  `results/classes.csv` are computed against those.

## 6. Section 6.3: guarantee adaptation from fixed assumptions

Section 6.3 holds the assumptions fixed and adapts only the guarantees. For a target (start, case study, trace,
learner) in `experiments/fixed_targets.tsv`, the search starts from the assumptions of a baseline solution with the
original guarantees, and runs only the guarantee loop of Algorithm 3 (`code/scripts/run_fixed_assumptions.py`). Its
learned solutions are compared with that baseline on guarantees only (`experiments/compare_fixed.py`).

Run in the container ([§3](#3-the-full-evaluation)):

```sh
bash experiments/run_baseline.sh gyro 0                 # the trivial solutions of the trace, if not made yet
bash experiments/run_fixed.sh gyro 0 fastlas            # one target, from the first trivial solution
bash experiments/run_all_fixed.sh 4                     # every target, five times, 4 in parallel
bash experiments/smoke_test_fixed.sh                    # PCar trace 0 end to end in about 10 minutes
```

Each target writes `code/tests/test_files/out/fixed_assumptions/<kind>_<case>_<trace>_<learner>_<run>/` and one
line of `code/tests/test_files/out/fixed.tsv`: search time and exit code, realisable candidates, learned solutions
and class. The paper's results are in `results/fixed_*.csv` (see `results/README.md`).

- **From a trivial solution** (54 targets): needs only this artifact and the trace's baseline (`run_baseline.sh`).
  It is compared with every trivial solution of the trace (RQ1).
- **From prior work** (11 targets): starts from the assumptions of Buckworth et al.'s answer, which this artifact does
  not include ([§5](#5-rq2-needs-the-tool-of-buckworth-et-al)). Give their answer for the target and the answers to
  compare with, e.g.
  `bash experiments/run_fixed.sh gyro 0 fastlas --theirs DIR/gyro_0_FastLAS/final.spectra DIR/gyro_0_FastLAS*/final.spectra`.
  As in the paper, the comparison keeps only the answers in Φ_b whose assumptions are equivalent to the start's.
  `run_all_fixed.sh` runs these targets when `BUCKWORTH_DIR` is set, with the layout of [§5](#5-rq2-needs-the-tool-of-buckworth-et-al).
- **The final step** enumerates unrealisable cores with MARCO here, as in the paper's Section 6.3 runs, where
  Spectra's Punch can miss cores. Elsewhere it uses Punch, except the baseline on GenBuf, which uses MARCO.
- **Arbiter with FastLAS**: the five merges did not finish in more than 40 h, so Merged carries a dagger in the paper.
  Each run's class is decided without the merge, and every trace is a success in its best run (details in
  `results/arbiter63/README.md`). The final step has no time limit by default, as in the paper. Set
  `FIXED_MERGE_SECONDS` (e.g. 3600) to stop each final step at that limit.

## 7. Regenerating the traces (optional)

The 60 traces are included. To regenerate them, build `java/executor` (SpectraSynthesizer/spectra-executor at
4643fe6 with `java/executor/controller.patch`) into `code/easy-downloads/spectra-executor.jar` and run
`python code/scripts/generate_case_study_3.py`. It writes to `code/case-studies-regenerated/`, never over the
included traces. Regenerated traces can differ from the included ones, since the generator is not deterministic. To
use them, put them in place of `code/case-studies/`.

## 8. Your own specification

To use the tool on your own Spectra specification and violation trace, see [USAGE.md](USAGE.md).

## 9. Without Docker

1. Install the tools of `THIRD_PARTY.md` at the versions given, following the `Dockerfile` step by step.
2. Install Python 3.10 (the paper's runs used 3.10.11), built with `--enable-shared`, then
   `pip install -r requirements.txt`.
3. Check that Spot's Python bindings import, since every search imports them: `python -c "import spot"`.
4. Check that ILASP finds `libpython3.10.so.1.0`, since it is linked against it:
   `ldd $SPEC_REPAIR_TOOLS/bin/ILASP`. If it does not, add the `lib/` of your Python to `LD_LIBRARY_PATH`.
5. Set these environment variables (the `Dockerfile` sets the same ones):

| Variable | Value |
|---|---|
| `SPEC_REPAIR_TOOLS` | a directory with `spectra-cli/…/spectra-cli.jar`, `spectra_toolbox.jar`, `bin/ILASP` and `bin/FastLAS-multi` |
| `SPEC_REPAIR_FASTLAS_BIN` | the FastLAS binary, `$SPEC_REPAIR_TOOLS/bin/FastLAS-multi` |
| `SPEC_REPAIR_JVM` | the `libjvm.so` of a Java 23 or later |
| `SPEC_REPAIR_LTLFILT` | Spot's `ltlfilt` |

The scripts of [§2](#2-smoke-test-a-few-minutes) to [§7](#7-regenerating-the-traces-optional) and `spec-repair.sh` then run as they are, without the `docker run` prefix.
