# results/trunc_vs_inf_2026-12-11/

Every failure of the paper's tables, rechecked under infinite-trace semantics next to the truncated semantics that
preference uses (read-only; paths in the scripts refer to our cluster). Behind the sentence of Section 6.1.4
that a failure can also arise when a learned solution splits a formula on the next value of an atom, and behind the note
on Elevator trace 2 with ILASP in Section 6.2.

Method (`scripts/tvi.py`): for every pair of specifications the class of a failure depends on (`scripts/tvi_collect.py`
writes them to `pairs.jsonl.gz`: 5,177 pairs over 99 units, of which 473 pairs over 4 units are Arbiter's, added after
the first collection), each needed implication is decided twice with Spot's
`ltlfilt`: under truncated semantics (`deps/trunc_spot.py`, the comparison semantics of the paper) and under infinite-trace
semantics (the same check with `G(!"__e")` added on the left, so the trace never ends). The class is recomputed under
each (`deps/classify.py`, the classes of Section 6.1.4). Sanity check: every truncated relation must equal the one the
journal's classes were computed from (`sanity_mismatches`, 0 everywhere). For each direction that fails under truncated
and holds under infinite semantics, the witness word of `LEFT & !RIGHT` and its length (positions before the end).
`scripts/tvi_inc.py` is the same check with compare_roots' incremental subsets, for GenBuf.

| File | Rows | Result |
|---|---|---|
| `tvi_62rq2_partial.tsv` / `.json` / `.log` | 6.2 RQ2 failures, 19 searches (GenBuf trace 3 with FastLAS apart) | one class changes: Elevator trace 2 with ILASP, failure → success, its assumption relation incomparable → preferred, witness of length 2 |
| `tvi_62rq2arb.*` | 6.2 RQ2 on Arbiter, 3 searches | no change |
| `tvi_63rq2_63rq1.*` | 6.3 RQ2 (Gyro from Buckworth et al., 15 runs) and RQ1 (better or equivalent, 60 runs) | no change |
| `tvi_arb63i.*` | 6.3 RQ1, Arbiter trace 0 with ILASP, run 1 (468 pairs) | failure → success: one direction that fails on truncated traces holds on infinite ones, with a one-state witness |
| `sidebyside_arbiter63/` | that Arbiter case: the merged solution, the start and the trivial solution spec_1, side by side (`sbs63.py`, `sbs63.json`) | spec_1's `G(a=false -> (g1=false & g2=false))` against the learned solution's forms of it, which condition on `next(...)` or `PREV(...)` (e.g. `G((a=false & next(g2=true)) -> (g1=false & g2=false))`): on infinite traces they imply spec_1's formula, on a one-state truncated trace the `next` forms do not constrain the last position |
| `genbuf_t3_fastlas_inc_running.log` | 6.2 RQ2, GenBuf trace 3 with FastLAS (`tvi_inc.py`) | did not finish before the artifact was archived: 21 of 28 checks done, all with the same verdict under both semantics |
| `units.json`, `collect.log`, `tvi_63.log` | the units and their recomputed classes (`collect.log` covers the first collection and ends with 0 mismatching classes over its 95 units) | |

MD5SUMS: md5 of every file here.
