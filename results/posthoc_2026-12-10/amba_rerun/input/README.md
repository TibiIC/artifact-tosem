# Corrected AMBA input for Buckworth et al.'s tool (9 Dec, Tibi's option (a))

## The fault in the 26 Nov input
`exp_2026-11-26_titus_input/amba/original.spectra`, made by its `to_titus_form.py`, rewrote g40 into DNF and dropped the disjuncts whose next-part is contradictory (`next(x) & next(!x)`).
- The script checked each rewrite only under INFINITE LTL (`ltlfilt --equivalent-to`). There the dropped disjuncts are false, so the rewrite passed.
- Under TRUNCATED, the paper's comparison semantics, `next(false)` holds at the last position of a truncated path.
- So the rewritten g40 was strictly stronger than ours.
- Witness: a one-step truncated path with hready and no grant.
- His tool never changed g40, so every AMBA FastLAS answer had guarantees strictly stronger than the original, which made Φ_b empty.

## The fix (`to_titus_form.py` here)
- `equivalent()` now requires equivalence under both INFINITE (spot, as before) and TRUNCATED (`spec_repair are_equivalent`; needs the artifact code on PYTHONPATH).
- When a rewrite fails the TRUNCATED check, the script retries it keeping `next(x) & next(!x)` conjunctions, in literal shapes his splitter reads.
- Only g40 needed the retry.

## Result
`amba/original.spectra` (rename.tsv applied, as before) differs from the 26 Nov input in the g40 line only.
- Check: all 8 assumptions and 55 guarantees are equivalent to `cmp_2026-12-02/code/.../amba/original.spectra` under TRUNCATED (`rq2_failure_analysis_2026-12-09/check1_all.py`).
- No formula needs rewriting for his splitter.
- Traces, `traces.json`, `rename.tsv` and `rename_vars.py` are copied unchanged from 26 Nov.

## Other case studies
They are unaffected. Every other input formula, including corrected Lift's, is equivalent under TRUNCATED (`check1_all.txt`).

## Runs
`exp_2026-12-09_buckworth_amba_r1..r5`: B4's `buckworth_slice.sbatch` with this input, both learners, 1 h cap. Queued after the hopper queue (`slurm_queue` `ba_r*`).
