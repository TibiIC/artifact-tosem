# results/

The files behind the paper's tables. Regenerate the tables without rerunning anything:

```
python tables/paper_rows.py results              # Tables 2 and 3 (Section 6.2), Tables 10 and 11 (Appendix C.3)
python tables/fixed_rows.py results              # Table 4 (Section 6.3)
python tables/fixed_trace_rows.py results        # Table 12 (Appendix C.3, the searches of Section 6.3)
python tables/fixed_comparison_rows.py results   # Table 13 (Appendix C.3, the solutions of Section 6.3)
```

On these files, the scripts reproduce the rows of Tables 2–4 and 10–13 exactly. Your own runs write `searches.csv`,
`classes.csv` and `rq4.csv` here too (`tables/build_csvs.py`). [QUICKSTART §3](../QUICKSTART.md#3-the-full-evaluation) keeps them in a Docker volume, apart from these.

The paper's searches ran with our code at commit 544f783, which this artifact's `code/` extends with the evaluation
scripts. Later analyses ran with the artifact code at commit c80ad7f of github.com/TibiIC/artifact-tosem.

## Section 6.2

| File | What | Source |
|---|---|---|
| `searches.csv` | per case study and learner: status, Unreal. and Found (medians of the five runs), search time (median, min, max), NumT and the baseline's time. A search stopped at the hour in run 1 was not run again. The `sets` column is no longer in the paper. | the five runs of every search; the baseline, with ColorSort 0, 1, 3, 4 rerun (below) |
| `classes.csv` | per case study and learner: \|Φ_l\|, RQ1 class, \|Φ_b\|, \|Φ_b\| solutions, RQ2 class | exact comparisons, no time limit |
| `rq4.csv` | per pair of traces: equivalent, weaker or incomparable | exact comparisons of Φ_l^i against Φ_l^j |
| `rq2_phib.csv` | per case study and learner: Buckworth et al.'s answers over their five runs, those their tool finished, \|Φ_b\|, solutions, RQ2 class | their tool's outputs (not included). AMBA: their tool rerun on a corrected input (`posthoc_2026-12-10/amba_rerun/`) |
| `buckworth_times.csv` | run times of their tool per case study and learner: runs, runs that answered before its own learning timeout, median, min and max over those | the wall time of their whole tool, on the same machines and limits; data only |
| `trivial_guarantees.csv` | per case study: whether every trivial solution keeps all guarantees (a former column of Table 11) | the trivial solutions |
| `rq3_resources.tsv` | per case study and learner: median and maximum memory peak, and the median shares of the search time spent learning and checking realisability (RQ3: 374 MB, 44.7% and 15.2% in the median). Searches stopped at the hour are in the `any_*` columns only. | the runs' logs, whose lines are in `posthoc_2026-12-10/rq3/` |
| `cache_off/` | RQ3's runs with both caches off: `per_run.tsv`, `per_search.tsv` | the 110 searches of the 11 specifications other than Arbiter, five runs each: 545 of 550 give the same solutions as with the caches, and the other 5, all AMBA trace 4 with ILASP, a subset at the hour. Arbiter's are in `posthoc_2026-12-10/arbiter62/` |
| `colorsort_baseline_2026-12-08/` | the baseline on ColorSort 0, 1, 3, 4, rerun: `baseline.tsv` (time, NumT) and its 396 trivial solutions | artifact code c80ad7f, on the paper's hardware |

## Section 6.3

| File | What | Source |
|---|---|---|
| `fixed_runs.csv` | per target and run: status, Found, Preferred, Merged, class on guarantees, time to the first solution. An empty Merged with solutions found marks a merge that did not finish (the dagger of Tables 4, 12 and 13). | the five runs of the 65 targets of `experiments/fixed_targets.tsv`; Arbiter in `arbiter63/` |
| `fixed_targets.csv` | per target: the guarantees the start removes or degrades, of how many | the start: the first trivial solution, or Buckworth et al.'s first answer |
| `fixed_baseline.csv` | per case study and start: the range of guarantees the baseline solutions remove or degrade (Table 13's Baseline) | every trivial solution, or Buckworth et al.'s answers |
| `fixed_guarantees.csv` | per search, over Φ_l: the range of guarantees a solution removes, and keeps only in degraded forms, and the solutions that change a guarantee no baseline solution changes (Table 13). The `*_text` columns count textual changes. | the merged solutions of the five runs |

On RQ2 in Section 6.3, each search is compared only with Buckworth et al.'s answers whose assumptions are equivalent
to those it starts from (`class_g`). `class_g_all_phib` keeps the class against all of Φ_b, for reference.

## Folders of later analyses

| Folder | What |
|---|---|
| `posthoc_2026-12-10/` | Arbiter in Section 6.2, the RQ3 extract, Table 11's counts, the Section 6.3 counts, the AMBA rerun of Buckworth et al.'s tool, and the counts up to semantic equivalence (its `README.md`) |
| `arbiter63/` | Section 6.3 on Arbiter: per-run results, the inputs of Tables 12 and 13, and the classes of the FastLAS searches, decided without the merges that did not finish |
| `trunc_vs_inf_2026-12-11/` | every failure of the paper rechecked under infinite-trace semantics next to the truncated semantics of preference |

The rows that need Buckworth et al.'s outputs cannot be regenerated from this artifact: the RQ2 columns of
`classes.csv`, `rq2_phib.csv`, `buckworth_times.csv`, and the rows of `fixed_runs.csv` that start from their answers.
