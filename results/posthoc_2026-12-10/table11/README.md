# results/posthoc_2026-12-10/table11/

The Asm. and Gar. columns of Table 11 (`tab:comparisons`, Appendix C.3): per benchmark, trace and learner, how many of
the original assumptions and guarantees the solutions of each tool change. `tables/paper_rows.py` reads the two TSVs.

| File | What |
|---|---|
| `table11.tsv` | every benchmark except Arbiter, one row per trace and learner |
| `table11_arbiter.tsv` | Arbiter, the same columns |
| `table11.py`, `table11_arbiter.py` | the scripts that wrote them (10 Dec 2026); the Arbiter one differs only in its input paths |

Columns, each a min and max over the solutions of one tool:
- `triv_*`: the trivial solutions (the published baseline set, `numt` in `searches.csv`). An original
  assumption or guarantee counts when its name is absent, since the trivial degradation only removes formulas.
  `triv_initial_removed` says whether any trivial solution removes an initial formula.
- `ours_*`: Φ_l, one representative per equivalence class. `ours_a_*` counts the assumptions degraded strictly (some
  form under the original name differs from the original's Spot form, and the original form is not among them).
  `ours_forms_*` counts the formulas under the degraded assumptions, the number in brackets in the table.
  `ours_a_removed_max` counts the removed assumptions and `ours_g_changed_max` the removed or strictly degraded
  guarantees. Both are 0 everywhere.
- `theirs_*`: the solutions of Buckworth et al. in Φ_b. An original formula counts when it is absent or not equivalent
  to theirs under the same name (`are_equivalent`, truncated semantics). `theirs_extra_names` lists their names that are
  not in the original.
- `*_n`: the number of solutions. In the table, -- marks a tool with none, and these counts agree with `numt` in
  `searches.csv` and with `phi_l` and `phi_b_solutions` in `classes.csv` (`paper_rows.py` checks this).

The scripts cannot run inside this artifact. They read the solution specifications on our cluster
(`/vol/bitbucket/tg4018`). The inputs were the original specifications, the trivial solutions (R9 of 26 Nov; ColorSort
0, 1, 3, 4 and Arbiter from the reruns of 8 and 10 Dec; Lift from the corrected Lift), the Φ_l representatives
(`phi_l.json`) and the answers of Buckworth et al. in Φ_b (the `rq2` JSON lines). The scripts ran there from an artifact
`code/` directory at c80ad7f, with the artifact's parser (`spec_repair`) and `scripts/compare_prior_work.py`:

```
python3 table11.py <out.tsv>
```
