# results/arbiter63/

Section 6.3 on Arbiter (trivial start, traces 0–4, both learners, five runs each): the files behind the Arbiter rows of
`fixed_runs.csv`, `fixed_targets.csv`, `fixed_baseline.csv` and `fixed_guarantees.csv`, and so behind the Arbiter cells of
Tables 4, 12 and 13. Paths in the scripts refer to our cluster (`/vol/bitbucket/tg4018/exp_2026-12-09_arbiter`); the runs
used the artifact code at commit c80ad7f of github.com/TibiIC/artifact-tosem.

```
python results/arbiter63/arbiter63_csv_rows.py results/arbiter63    # the Arbiter rows of the four CSVs
python tables/fixed_rows.py results                                 # Table 4: Arbiter & 0--4 & trivial & 3250 & 642 & 1170\textsuperscript{\dag} & 5 & & & & & & & 5 & 9.0 (5.6--12.0)  (S 5 FastLAS, F 5 ILASP)
```

| File | What |
|---|---|
| `runs.tsv` | per run, trace and learner: status, search seconds, final specs on disk, final-step rc, Preferred, Merged, RQ1 class, the time to the first valid solution (`scripts/arbiter_rows63.py`); FastLAS: Preferred, Merged and class empty (merges not finished) |
| `stage1/` | per FastLAS search, the stage 0 and stage 1 lines of `filter_then_merge.py`, the source of FastLAS's Preferred: runs 1 and 2 from the post-processing runs, runs 3–5 from `scripts/stage1_only.py` (stages 0 and 1 only; on run 1 trace 0 it reproduces their 118) |
| `bench.tsv`, `table12.tsv` | per trace and learner: status counts, Found / Preferred / Merged per run and their medians, First (median, min, max) |
| `table13.tsv` | per trace and learner over Φ_l: Removes, Degrades and Outside, textual and strict (a degraded form equivalent to the original formula does not count); the paper's Table 13 uses the strict columns |
| `degrades.tsv` | per trace: min–max guarantees the trivial solutions remove (1–2 of 4) |
| `classes/` | the FastLAS class of every run without the merges: early S, tests (a), (i), (ii) on the union of each search and the trace's two trivial solutions (`compare_roots.py` and Spectra), the scripts, per-search evidence (JSON lines, the union U, R and W as `.spectra`), `classes.tsv` |
| `arbiter63_csv_rows.py` | turns the files above into the CSV rows; checks each stage-1 log against `runs.tsv` |
| `scripts/` | `arbiter_rows63.py` (runs, bench, Tables 12 and 13), `sem63arb.py` (semantic classes of Φ_l, as `posthoc_2026-12-10/sem63`), `gexplain63.py` (per-guarantee changes), `stage1_only.py`; `deps/runs626.py` is the helper they import |

Results:
- **ILASP**: every search found 170 solutions within the hour in every run, kept 40 after filtering and merged them
  into 234; every run is a failure against the trivial solutions (spec_1 of each trace, which removes guarantee1_1 and
  guarantee2_1, is incomparable to every merged solution). Run 5 of trace 4 stopped at 48 GiB after 3,502 s; its 170
  solutions were post-processed as usual (status `rc=1` in `fixed_runs.csv`, as that file records running out of memory).
- **FastLAS**: Found 338–621 and Preferred 71–126 per run. Its merges did not finish: the dagger for Merged in Tables 4
  and 12 and for Φ_l, Removes, Degrades and Outside in Table 13, and an empty Merged in `fixed_runs.csv`. Its class is
  decided exactly without the merges (`classes/`, README there): 13 runs S, 12 F; every trace has an S run, so each
  search is S by the class of its best run, the rule the tables apply when the runs of a search differ. `tables/fixed_rows.py`, `fixed_trace_rows.py` and
  `fixed_comparison_rows.py` print the dagger for a search that found solutions but has no merged count. The final
  step's MARCO (`SPEC_REPAIR_TRIVIALGD_CORES=marco`) had not finished any FastLAS merge after more than 40 hours.

MD5SUMS: md5 of every file here.
