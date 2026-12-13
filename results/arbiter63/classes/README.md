# Arbiter 6.3 FastLAS: classes without the merges (13 Dec 2026)

The 25 FastLAS merges (runs 1–5 × traces 0–4) did not finish, so their merged solutions (the maximal realisable subsets,
MSS, of each union U) are not known. The class of each search against the trace's trivial solutions is still decided
exactly, from U and the two kept trivial specifications x ∈ {spec_0, spec_1} of the trace, by the tests below. Every
comparison is `compare_roots.py` itself (artifact code `fixed/art/code`, c80ad7f; `gar` relation, TRUNCATED semantics,
as `compare_fixed.py`), run in process with runpy; every realisability verdict is Spectra's, through `_spectra_oracle(U)`,
the oracle the merge uses. U is built as `merge_specs` builds it (numbered preferred specs, `reduce(merge)`).

## Tests

- **Early S** (`scripts/early_s2.py`): a realisable preferred spec p with p ≻ x (gar "<"). Every realisable guarantee
  set of U lies in some MSS (Arbiter has no initial guarantee), so that MSS ≻ x too. Found for spec_0 in all 25
  searches (p = the first preferred spec, realisable); for spec_1 in none.
- **(a)** (`scripts/decide_s.py`): a realisable R ⊆ U with ∧R ⇒ ∧spec_1. R = for each guarantee r of spec_1, the
  formula of U equal to r, or the sub-collection of U with which compare_roots' piece loop proves r. Then some MSS
  M ⊇ R has ∧M ⇒ ∧spec_1. Confirmed by `compare_roots.py(R, spec_1)`.
- **(i)** (`scripts/decide_class.py`): if U ⇏ g for a guarantee g of x, no MSS is ⪰ x (every MSS is ⊆ U).
  `compare_roots.py(U, x)` names the first failing g, with a witness word that every formula of U accepts.
- **(ii)** (`scripts/decide_class.py`): W = {g ∈ U : x ⇒ g}. Some MSS M has M ⪯ x iff M ⊆ W; when Spectra says W is
  realisable, that holds iff W itself is an MSS (W ∪ {h} unrealisable for every h ∈ U \ W). W realisable and not an
  MSS: no MSS ⪯ x, so none is equivalent to x and none is strictly weaker (no overshoot on x).

## Class rule

- **S**: early S for spec_0, (a) for spec_1, and (ii) on spec_1 (W realisable, not an MSS: the MSS above R is not
  equivalent to spec_1, so strictly stronger). With (ii) exact on both x, B collapses into S and O is excluded.
- **F**: (i) fails for spec_1 (no MSS ⪰ spec_1, so neither S nor B) and (ii) on spec_1 is exact with W not an MSS (no
  MSS ⪯ spec_1): spec_1 is incomparable to every MSS. (ii) on spec_0 also gives W not an MSS, so no overshoot: F, not O+F.
- A search whose runs differ in class is reported in the class of its best run (S, B, O, F, in that order; Tibi's
  reporting rule).

## Result (`classes.tsv`, from `scripts/summarise.py logs`)

| Trace | run 1 | run 2 | run 3 | run 4 | run 5 | best run |
|---|---|---|---|---|---|---|
| 0 | S | S | S | F | F | S |
| 1 | S | S | S | F | F | S |
| 2 | S | S | S | F | F | S |
| 3 | S | F | S | F | F | S |
| 4 | S | F | F | F | S | S |

13 S and 12 F over the 25 searches; S on every trace by its best run. Merged stays unknown (the merges did not finish).

## Why runs differ (`run_split/`)

The unions differ by run. On trace 0, run 1 (S) and run 4 (F): spec_1's `G(a=false -> (g1=false & g2=false))` is implied
by run 1's union, through its current-state form `G((a=false & g2=false) -> (g1=false & g2=false))` together with the
guarantee3_1 variants and `G(g1=false | g2=false)`. Run 4's union lacks every such form; compare_roots' witness is the
one-state truncated trace `!a & g1 & !g2 & r1 & !r2` (`witness_r4t0.txt`), which every formula of run 4's union accepts.
The form is in 35 of run 1's 591 found specifications and in none of run 4's 368: the difference comes from what FastLAS
found within the hour, not from the filter.

## Files

- `scripts/`: `early_s2.py`, `decide_s.py`, `decide_class.py`, `decide_chain.sh`, `earlys_host.sh` (how they ran: one
  process per lab host, inputs on local /tmp, nice 19, under memcap), `summarise.py`.
- `logs/`: the VERDICT (early S), DECIDE_S ((a)), PART and DECIDE ((i), (ii)) JSON lines of every search, per host.
  r3t1 was run twice (gpu07); both runs gave S.
- `specs/<search>/`: U, R and W as `.spectra` files.
- `baseline/`: the trivial solutions of each trace (spec_0, spec_1).
- `run_split/`: the trace-0 unions of runs 1 and 4, the diff, `split_check.py` and the witness.
