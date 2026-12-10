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
MD5SUMS: md5 of every file here.
