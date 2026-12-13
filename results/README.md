# results/

The CSVs behind the paper's tables, as of 13 Dec 2026. Regenerate the tables without rerunning anything:

```
python tables/paper_rows.py results      # tab:summary_fastlas, tab:summary_ilasp (Section 6.2), tab:comparisons, tab:searches (Appendix C.3)
python tables/fixed_rows.py results      # tab:guarantee_adaptation (Section 6.3)
python tables/fixed_trace_rows.py results  # tab:searches_ga (Appendix C.3, the searches of Section 6.3)
(cd tables && python fixed_comparison_rows.py ../results)  # tab:comparisons_ga (Appendix C.3, the solutions of Section 6.3)
```

Your own runs write `searches.csv`, `classes.csv` and `rq4.csv` here too (`tables/build_csvs.py`), so keep a copy of these
first. On the paper's CSVs, these scripts reproduce the rows of Tables 2–4 and 10–13 exactly.

| File | What | Source (one line) |
|---|---|---|
| `searches.csv` | per benchmark and learner: status, Unreal. and Found (medians of the five runs; a search stopped at the hour in run 1 was not run again), search time median/min/max of the five runs, Sets (no longer in the paper), NumT and baseline time | five runs per search at 544f783 (Lift: corrected Lift); baseline R9, except ColorSort 0, 1, 3, 4, rerun on 8 Dec (below) |
| `classes.csv` | per benchmark and learner: \|Φ_l\|, RQ1 class, \|Φ_b\|, \|Φ_b\| solutions, RQ2 class | exact comparisons (compare_roots, no time limit); RQ2 as in `rq2_phib.csv` |
| `rq4.csv` | per pair of traces: equivalent / weaker / incomparable | exact comparisons of Φ_l^i against Φ_l^j |
| `rq2_phib.csv` | per benchmark and learner: answers of Buckworth et al. over their five runs, those their tool finished, \|Φ_b\| (distinct), solutions, RQ2 class | their tool's outputs (not included); unfinished answers (written after its own learning timeout, unchecked) left out; AMBA: their tool rerun on the corrected input (g40 equivalent under truncated semantics too, `posthoc_2026-12-10/amba_rerun/`) |
| `buckworth_times.csv` | run times of their tool, per benchmark and learner: runs, runs that answered before its own learning timeout (kept), status counts, median/min/max over the kept runs | srun wall time of their whole tool, same machine and limits; data only, their tool is not included |
| `colorsort_baseline_2026-12-08/` | ColorSort 0, 1, 3, 4 baseline rerun: `baseline.tsv` (time, NumT) and the 396 trivial solutions (`trivial_solutions.tar.gz`) | artifact c80ad7f on the paper's hardware (Punch, 1 core, 48 GB); the R9 runs had stopped them in an old hitting-set search |
| `fixed_runs.csv` | Section 6.3, per target and run: status, Found, Preferred, Merged, class on guarantees, time to the first solution; an empty Merged with solutions found marks a merge that did not finish (the dagger of Tables 4, 12 and 13); a search whose runs differ in class is reported in the class of its best run (Arbiter with FastLAS) | the five runs of the 47 published targets, plus ColorSort 0, 1, 3, 4 (trivial start, 8–9 Dec, no solution) and Arbiter 0–4 with both learners (trivial start, 10–12 Dec; `arbiter63/`) |
| `fixed_targets.csv` | Section 6.3, per target: guarantees the start solution removes or degrades, of how many | the start: spec_0 of the trivial solutions, or the first answer of Buckworth et al. |
| `fixed_baseline.csv` | Section 6.3, per benchmark and start: min/max guarantees the baseline solutions remove or degrade (Baseline of Table 13) | every trivial solution of the benchmark; the start of each learner for Buckworth et al. |
| `fixed_guarantees.csv` | Section 6.3, per search over Φ_l: range of guarantees a solution removes and keeps only in degraded forms, solutions changing a guarantee no baseline solution changes (Table 13); `*_text` columns count textual changes | merged solutions of the five runs; a guarantee that keeps its original formula among its forms is not degraded |
| `rq3_resources.tsv` | per benchmark and learner: median and maximum memory peak of the five runs, median shares of the search time spent learning and checking realisability (6.2 RQ3: 374 MB in the median; 44.7% and 15.2%) | the runs' logs (last PERFMEM cgroup peak; PERFSUM of finished calls over the search time), whose PERFMEM and PERFSUM lines are in `posthoc_2026-12-10/rq3/perf_lines.tsv.gz`, with `rq3_from_extract.py` to recompute this file from them; searches stopped at the hour are outside the paper's medians and given in the `any_*` columns, where an unfinished learning task is not counted |
| `trivial_guarantees.csv` | Section 6.2, per benchmark: whether every trivial solution keeps all guarantees (Guarantees of Table 11) | the published trivial solutions |
| `posthoc_2026-12-10/` | the scripts and outputs behind the four files above, the AMBA rerun of their tool, the bottleneck of the searches stopped at the hour, and the durations of the final steps | read-only analyses of the published runs (paths refer to our cluster) |
| `arbiter63/` | Section 6.3 on Arbiter: per-run results, the stage-1 lines behind FastLAS's Preferred, Tables 12 and 13 inputs, and `arbiter63_csv_rows.py`, which writes the Arbiter rows of the four `fixed_*.csv` files | wave of 10–12 Dec on our cluster, artifact code c80ad7f; FastLAS merges not finished |
| `trunc_vs_inf_2026-12-11/` | every failure of the paper rechecked under infinite-trace semantics next to the truncated semantics of preference: one class changes in 6.2 (Elevator 2, ILASP) and the Arbiter 6.3 case of Section 6.1.4's note, with its one-state witness | read-only rechecks of the published comparisons (paths refer to our cluster); GenBuf 3 with FastLAS still running |
| `cache_off/` | RQ3's caches-off ablation: `per_run.tsv`, `per_search.tsv` (verdict against the caches-on sets, times) | all 110 searches, five runs each with both caches off (550 runs; 545 equal to the caches-on sets, 5 a subset at the hour, all AMBA trace 4 with ILASP) |

Notes
- Section 6.3, RQ2 (Buckworth start): each search is compared only with his answers whose assumptions are equivalent to
  those it starts from (`class_g`); `class_g_all_phib` keeps the class against all of Φ_b, for reference.
- The Buckworth-start rows of `fixed_runs.csv`, the RQ2 columns of `classes.csv`, `rq2_phib.csv` and `buckworth_times.csv`
  cannot be regenerated from this artifact, since they need the outputs of their tool.
