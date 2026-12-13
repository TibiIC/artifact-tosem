# Using the tool on your own specification

`QUICKSTART.md` reproduces the paper's evaluation. This file is for using the tool itself. Give it a Spectra
specification and a violation trace, and it returns new specifications that admit the trace and stay realisable.
It runs Algorithm 3 of the paper, the search and then the final step merge(filterPreferred), with a time limit on each.

## Dependencies

Build the Docker image once (QUICKSTART.md [§0](QUICKSTART.md#0-prerequisites) and [§1](QUICKSTART.md#1-install)). Without Docker, install the tools as in QUICKSTART.md [§9](QUICKSTART.md#9-without-docker).

## Run it

```
./spec-repair.sh SPEC.spectra TRACE.txt
```

For example, on Minepump and its first violation trace:

```
./spec-repair.sh code/case-studies/minepump/original.spectra \
                 code/case-studies/minepump/violation_trace_0.txt -o minepump_out
```

| Option | Default | |
|---|---|---|
| `-o`, `--out DIR` | `./<spec>_<trace>_out` | the output folder |
| `-l`, `--learner NAME` | `fastlas` | the learner, `fastlas` or `ilasp` |
| `--search-time SECONDS` | `600` | the time limit of the search, `0` for none |
| `--merge-time SECONDS` | `600` | the time limit of the final step, `0` for none |
| `--log` | off | keep the logs of how the solutions were found, in `DIR/logs/` |

The paper's runs gave the search 1 h and the final step no limit (`--search-time 3600 --merge-time 0`). The Java heap of the realisability checks is 40 GB by default; set `SPEC_REPAIR_JVM_HEAP`, for example `SPEC_REPAIR_JVM_HEAP=8g`, to lower it.

## Input

**The specification** is a realisable boolean GR(1) specification in Spectra, in the form of the case studies in
`code/case-studies/`. Variables are `env boolean` or `sys boolean`. Each assumption and guarantee has a `-- name`
header, with its formula on the next line, in one line. A formula is initial (no temporal operator), an invariant
`G(…)`, a justice `GF(…)`, or a response `G(a -> F(b))`, which Spectra specifications usually write as
`pRespondsToS(a, b)`. It may use `!`, `&`, `|`, `->`, `next`, `PREV`, and `x=true` or `x=false` for a variable `x`.

Enumerations, integers, arrays, `<->`, `U`, `define`, predicates, monitors, imports and patterns are not supported.
Some of them load without an error but are read wrongly, so keep to the form above. For enumerations and `<->`,
`desugar_spectra_text` in `code/spec_repair/diagnosis/enum_desugar.py` rewrites a specification into this form.

**The trace** lists the value of every variable at every time point, as `holds_at` and `not_holds_at` facts with
one trace name. It must violate at least one assumption that is not initial. From Minepump's trace 0:

```
not_holds_at(highwater,0,trace_name_0).
not_holds_at(methane,0,trace_name_0).
not_holds_at(pump,0,trace_name_0).

not_holds_at(highwater,1,trace_name_0).
holds_at(methane,1,trace_name_0).
holds_at(pump,1,trace_name_0).
```

Before the search starts, the tool checks that the specification is realisable and that the trace violates an
assumption that is not initial. When either check fails, it stops, and an error message is written to `summary.txt`.

## Output

- `DIR/solutions/spec_<n>.spectra` are the new specifications. Each one is realisable and admits the trace. The
  tool never changes the initial formulas.
- `DIR/summary.txt` says how the search and the final step ended, and what `solutions/` holds.

The tool runs in two steps. The search finds realisable candidates, and the final step, merge(filterPreferred),
keeps the preferred ones and merges them. When both finish, `solutions/` holds the merged specifications. A search
stopped at its time limit passes on the candidates it found so far. A final step stopped at its time limit leaves
the candidates kept by filterPreferred in `solutions/`, or all the candidates if filterPreferred did not finish
either, and `summary.txt` says that they are not merged.

## Logs

With `--log`, or when a run fails, `DIR/logs/` keeps everything the run wrote.

| File | |
|---|---|
| `solution_order.tsv` | every realisable candidate in the order found, with the time, the number of learning steps that led to it, and whether it came from adapting the assumptions (`asm`) or the guarantees (`gar`) |
| `progress.log` | one line per step of the search: each node, learning task and solution, with times |
| `search.log` | the search's full output: `progress.log` plus the timing of every realisability check and learning task, and a `SOLUTION` line for each candidate |
| `log.txt` | one line per candidate, with how many learning steps led to it |
| `status.txt` | the state of the search when it ended |
| `intermediate_specs/` | the unrealisable candidates the search went through |
| `final_specs/` | the realisable candidates, named as in `solution_order.tsv` |
| `preferred_specs/` | the candidates left after filterPreferred |
| `preferred_merged_specs/` | the learned solutions, when the final step finished |
| `final_step.log` | the progress of the final step |
