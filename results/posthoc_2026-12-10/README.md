# results/posthoc_2026-12-10/

Results computed after the main runs, copied read-only from our cluster. Paths in the scripts refer to the cluster
(`/vol/bitbucket/tg4018/…`) and to the artifact code at commit c80ad7f of github.com/TibiIC/artifact-tosem. Each
`.tsv` sits next to the `.py` that wrote it. `MD5SUMS` has the md5 of every file here.

## arbiter62/

Section 6.2 on Arbiter, the 12th specification, run after the other eleven with the same scripts and settings.

| File | What |
|---|---|
| `inputs/` | the specification and its five violation traces (as in `code/case-studies/arbiter/`), with `traces.json` |
| `searches.csv`, `classes.csv`, `rq4.csv` | the Arbiter rows of the CSVs of `results/` (`arbiter_rows62.py`) |
| `rows.tex` | the 6.2 table rows as first generated with Arbiter, in an earlier format |
| `baseline.tsv` | the trivial solutions of each trace |
| `final_step62.sh`, `final_step62.tsv` | the final step on every search, as for the other specifications |
| `comparisons.jsonl`, `phi_l.json` | the pairwise comparisons (RQ1, RQ2, RQ4) and the learned solutions they use |
| `rq2_arbiter.jsonl`, `buckworth_kept_times_arbiter.*` | RQ2 against Buckworth et al.'s answers, and the times of their kept answers |
| `cache_off_per_run.csv`, `cache_off_per_search.tsv` | the runs with both caches off (RQ3) |
| `provenance.csv` | for every search: the runs, the final step and the comparison code it comes from |
| `c1/` | the sizes of the 12 specifications and how each of the 60 traces was generated, with Arbiter added (Appendix C.1) |

## rq3/

The memory peaks and the shares of learning and realisability checks in Section 6.2 (RQ3).
`perf_lines.tsv.gz` holds the PERFMEM and PERFSUM lines of every run log. `rq3_from_extract.py` turns it into
`results/rq3_resources.tsv` byte for byte (QUICKSTART §4). `rq3_extract.py` made the extract on the cluster,
`rq3_60.py` gives the numbers over the 60 case studies, and `rq3_per_search.tsv` gives them per search.

## table11/

The Asm. and Gar. counts of Table 11, per case study and tool. See its `README.md`.

## guarantees63/

Section 6.3 counts behind Table 13 and the 6.3 text.

| File | What |
|---|---|
| `table13.tsv` | per search: Removes, Degrades (textual and strict), changed and Outside, over Φ_l |
| `degrades63.tsv` | the range of guarantees the baseline solutions remove; `colorsort_degrades/` has ColorSort's |
| `gar_keep63.tsv` | whether every, no or some learned solution keeps every guarantee |
| `gar_keep63_rq1*.tsv` | Gyro and Lift: the relation between learned and trivial guarantees (`_all`: every relation) |
| `ftm63_implication_times.tsv` | the slowest implication check of every 6.3 final step (at most 52.9 s) |
| `bottleneck.tsv` | for searches stopped at the limit or out of memory: time per kind of call, and the call running at the stop |
| `ftm62_mtimes.tsv` | 6.2 final step durations, reconstructed from file times |

## amba_rerun/

Buckworth et al.'s tool rerun on a corrected AMBA input (five runs), for RQ2 on AMBA.

| File | What |
|---|---|
| `buckworth_kept_times_amba_rerun.*` | per trace and learner, the times of their kept answers |
| `rq2/` | RQ2 on AMBA: Φ_b and the classes (`rq2_amba_rerun.jsonl`, with the scripts that made it) |
| `input/` | the corrected AMBA input, the old one for the diff, and how it was corrected (`README.md` there) |

## sem63/

Section 6.3 counts up to semantic equivalence: two learned solutions are the same when their assumption sets and
their guarantee sets are both equivalent (truncated semantics, as `compare_roots.py`).

| File | What |
|---|---|
| `per_run.tsv` | per search and run: learned, preferred (the merge inputs), merged, and the number of distinct solutions, textual and semantic |
| `per_search.tsv` | Φ_l textual against Φ_l semantic per search |
| `rd63_semantic.tsv` | Table 13's Removes, Degrades and Outside over one solution per semantic class (no class has members that disagree) |
| `classes/<id>.json` | every class with its members |
| `sem63v2.py` | the run (`sem63.py` is the first version, and `v1_check/` compares the two) |
| `crosscheck.*` | 80 pairs rechecked with `scripts/compare_roots.py`, all agreeing |
