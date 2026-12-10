# Results of 10 Dec 2026 for the artifact (copied from the DoC cluster, read-only)

guarantees63/  (from /vol/bitbucket/tg4018/paper_rows_2026-12-04/guarantees63_2026-12-10/; each .tsv with the .py that wrote it)
  table13.tsv            Table 13: per 6.3 search, R / D (textual) / D_strict / changed / OUTSIDE over Phi_l
  degrades63.tsv         Degrades column: min-max removed by all trivial solutions (+ Buckworth starts from paper_inputs.md)
                         colorsort_degrades/: exp_2026-12-08_fixed_cs/degrades.py, run.sh and its outputs t*.txt (ColorSort input)
  gar_keep63.tsv         6.3 Guarantees column: every / none / some learned solution keeps every guarantee
  gar_keep63_rq1*.tsv    Gyro / Lift: learned vs trivial guarantee relation (_all = every relation, plain = "=" and "<")
  ftm63_implication_times.tsv  published 6.3 final steps: slowest ltl_implication per run (max 52.9 s)
  bottleneck.tsv         stopped / OOM searches: time per call kind and the call running at the stop
  ftm62_mtimes.tsv       6.2 final step durations reconstructed from file times (no logs survive)
amba_rerun/  (Buckworth et al.'s tool on the corrected AMBA input, exp_2026-12-09_buckworth_amba_r1..r5)
  buckworth_kept_times_amba_rerun.tsv (+ .py)   per (trace, learner), buckworth_kept_times.tsv format
  rq2/rq2_amba_rerun.jsonl (+ rq2_roots_rerun.py, sol_check.py, classify.py, phi_l.json)   RQ2 Phi_b and classes
  input/original.spectra  the corrected AMBA input; G40_CHANGE.txt; README.md and to_titus_form.py of the fix;
                          original.spectra.2026-11-26 = the old input, for the diff
sem63/  6.3 counts up to SEMANTIC equivalence (/vol/bitbucket/tg4018/sem63_2026-12-10; lab gpu06 + gpu08, 10 Dec; code c80ad7f)
  Merged specs per run = preferred_merged_specs of every run with ftm rc 0, minus the non-initial ones (as bench63/table13);
  equivalent iff assumption sets and guarantee sets are both equivalent (truncated semantics, root_comparison.set_implies_by_roots,
  both directions, whole set on the left, as compare_roots); classes by first fit against one representative per class.
  per_run.tsv        per search x run: learned, preferred (= merge inputs), merge outputs, non-initial removed, merged, textual, semantic
  per_search.tsv     Phi_l textual (= bench63.json phi_l, 0 mismatches) vs Phi_l semantic, assumption sets, checks, seconds
  rd63_semantic.tsv  Table 13's R / D / OUTSIDE (table13.py definitions and baselines) over one representative per semantic class
                     (fewest formulas); rd_differ / outside_differ = classes whose members disagree (0 everywhere)
  classes/<id>.json  every class with its members, per run and over Phi_l (sem63v2.py output)
  sem63v2.py (the run), sem63.py (v1, no word-pool filter), sem63_tables.py, split.py/split.txt (host split)
  v1_check/          v1 vs v2 on trivial_pcar_3_fastlas (identical classes, every run) and v2 on trivial_gyro_0_fastlas
  crosscheck.py/.jsonl  40 member-vs-representative pairs and 40 representative pairs re-checked with scripts/compare_roots.py: 80/80 agree
MD5SUMS: md5 of every file here.
