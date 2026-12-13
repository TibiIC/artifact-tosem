# Corrected AMBA input for Buckworth et al.'s tool

Buckworth et al.'s tool reads specifications in its own syntax, so each of our specifications is rewritten for it by
`to_titus_form.py`. This folder has the corrected AMBA input and the script that made it.

## The fault in the first input
The first AMBA input (`original.spectra.2026-11-26`) rewrote guarantee g40 into disjunctive normal form and dropped
the disjuncts whose next part is contradictory (`next(x) & next(!x)`).
- The script checked each rewrite only under infinite-trace LTL (`ltlfilt --equivalent-to`). There the dropped
  disjuncts are false, so the rewrite passed.
- Under truncated semantics, the paper's comparison semantics, `next(false)` holds at the last position of a
  truncated path, so the rewritten g40 was strictly stronger than ours. A witness is a one-step truncated path with
  hready and no grant.
- Their tool never changed g40, so every AMBA answer with FastLAS had guarantees strictly stronger than the original,
  which made Φ_b empty.

## The fix (`to_titus_form.py` here)
- `equivalent()` now requires equivalence under both infinite-trace semantics (Spot, as before) and truncated
  semantics (`spec_repair`'s `are_equivalent`, with the artifact code on PYTHONPATH).
- When a rewrite fails the truncated check, the script retries it keeping the `next(x) & next(!x)` conjunctions, in
  literal shapes their tool reads. Only g40 needed the retry.

## Result
`original.spectra` differs from the first input in the g40 line only. All 8 assumptions and 55 guarantees are
equivalent to ours under truncated semantics, and no formula needs further rewriting for their tool. `G40_CHANGE.txt`
shows the change. The other case studies are unaffected: every other input formula, including Lift's, is equivalent
under truncated semantics. The variable renaming, the traces and the equivalence checks stayed on our cluster.

## Runs
Their tool ran five times on this input, with both learners and the 1 h limit, as for the other case studies.
