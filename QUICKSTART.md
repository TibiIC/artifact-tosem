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

**Code blocks.** A block headed *Run on your machine* holds commands you type in a terminal, in this folder. A block
headed *Output* shows what a command prints; you do not type it.

```text
artifact-tosem/
├── QUICKSTART.md         this file
├── USAGE.md              using the tool on your own specification and trace
├── evaluate.sh           runs the paper's experiments in one command (§3)
├── experiments.conf      its settings, the paper's by default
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

`./evaluate.sh smoke` ([§3](#3-the-full-evaluation)) runs the same test and keeps its outputs in `evaluation/out/`.

## 3. The full evaluation

Run on your machine:

```sh
./evaluate.sh
```

It runs the experiments of `experiments.conf`, Section 6.2 and then Section 6.3, with the paper's settings. To change
what runs and how, edit that file; its comments explain each setting.

- `EXPERIMENTS`: any of `smoke`, `smoke-6.3`, `6.2`, `cacheoff` (RQ3's runs with both caches off), `6.3` and `tables`.
  `./evaluate.sh 6.2` runs only the ones it names, whatever the file says.
- `OUTPUT` (default `evaluation/`): `out/` gets the outputs of every search, `results/` the CSVs (the paper's files
  at first, then those your runs regenerate), and `tables/` the tables and Figure 3
  ([§4](#4-tables-and-figure)). A copy of the settings is kept there as `experiments.conf`. Running again with the
  same folder adds to it.
- `JOBS`: searches in parallel. Choose it by memory, since a search may use up to 48 GB on ColorSort (40 GB Java heap).
- `CASES`, `TRACES`, `LEARNERS`, `ROUNDS`: the benchmarks, and how many times every search runs. The paper's 120
  searches (12 specifications × 5 traces × 2 learners) run five times each. The tables need every benchmark, so with
  fewer, Section 6.2 writes only the CSVs.
- `SEARCH_SECONDS`, `BASELINE_SECONDS`, `FIXED_MERGE_SECONDS`: the time limits, 0 for none.
- `BUCKWORTH_DIR`: Buckworth et al.'s answers ([§5](#5-rq2-needs-the-tool-of-buckworth-et-al)).
- `./evaluate.sh -c FILE` reads another settings file, so several can sit side by side.

Section 6.2 runs every search, then the baseline on the 60 case studies, the final step on every search that found
solutions, the comparisons, and the tables. The settings the file does not list (the FastLAS hypothesis cap, the
caches) are the paper's, in `experiments/settings.sh`.

The comparisons are exact (Spot, no time limit), and most take seconds.

## 4. Tables and figure

`results/` holds the files of the paper's runs, so every table can be regenerated without rerunning anything.

Run on your machine:

```sh
./evaluate.sh tables
```

It writes `tables_6.2.tex` (Tables 2, 3, 10, 11), `tables_6.3.tex` (Tables 4, 12, 13) and `learner_times.pdf`
(Figure 3) to `evaluation/tables/`. With a new output folder, it builds them from the paper's
files, and after your runs of [§3](#3-the-full-evaluation), from yours.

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

Run on your machine:

```sh
docker run --platform linux/amd64 --rm -v "$PWD:/host" spec-repair-tosem python \
    results/posthoc_2026-12-10/rq3/rq3_from_extract.py results/posthoc_2026-12-10/rq3/perf_lines.tsv.gz /host/rq3_resources.tsv
```

The classes of RQ1 and RQ2 (Section 6.1.4) are computed by `tables/classify.py`: *success* or else *better or
equivalent* when one holds, and otherwise *overshoot*, *failure*, or both. `--` means no comparison, because one
side returned no specification.

## 5. RQ2 needs the tool of Buckworth et al.

RQ2 compares our solutions with those of Buckworth et al. (SEAMS 2023). Their tool and its outputs are **not** part
of this artifact. With their outputs in `DIR/<case study>_<trace>_<FastLAS|ILASP>[_<run>]/final.spectra`, set
`BUCKWORTH_DIR=DIR` in `experiments.conf`, and Section 6.2 fills the RQ2 columns like RQ1's.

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

Run on your machine:

```sh
./evaluate.sh smoke-6.3    # PCar trace 0 end to end, in about 10 minutes
./evaluate.sh 6.3          # every target of experiments/fixed_targets.tsv, with the settings of experiments.conf
```

Each target writes `out/fixed_assumptions/<kind>_<case>_<trace>_<learner>_<run>/` and one line of `out/fixed.tsv` in
the output folder: search time and exit code, realisable candidates, learned solutions and class. The paper's
results are in `results/fixed_*.csv` (see `results/README.md`), which Tables 4, 12 and 13 are built from. We
aggregated those files from the runs on our cluster, and `./evaluate.sh tables` does not rebuild them from your runs,
so compare your `fixed.tsv` with `results/fixed_runs.csv`.

- **From a trivial solution** (54 targets): needs only this artifact and the trace's baseline, which is made first
  when missing. It is compared with every trivial solution of the trace (RQ1).
- **From prior work** (11 targets): starts from the assumptions of Buckworth et al.'s answer, which this artifact does
  not include ([§5](#5-rq2-needs-the-tool-of-buckworth-et-al)). `./evaluate.sh 6.3` runs these targets when `BUCKWORTH_DIR` is set, with the layout of
  [§5](#5-rq2-needs-the-tool-of-buckworth-et-al). As in the paper, the comparison keeps only the answers in Φ_b whose assumptions are equivalent to the start's.
- **The final step** enumerates unrealisable cores with MARCO here, as in the paper's Section 6.3 runs, where
  Spectra's Punch can miss cores. Elsewhere it uses Punch, except the baseline on GenBuf, which uses MARCO.
- **Arbiter with FastLAS**: the five merges did not finish in more than 40 h, so Merged carries a dagger in the paper.
  Each run's class is decided without the merge, and every trace is a success in its best run (details in
  `results/arbiter63/README.md`). The final step has no time limit by default, as in the paper. Set
  `FIXED_MERGE_SECONDS` (e.g. 3600) in `experiments.conf` to stop each final step at that limit.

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

`evaluate.sh` and `spec-repair.sh` then run without Docker, and so do the scripts of `experiments/` and `tables/`.
Without Docker, `evaluate.sh` writes to this folder's `code/tests/test_files/out/`, `results/` and `tables/out/`.
