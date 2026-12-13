"""
The Arbiter rows of the Section 6.3 CSVs (fixed_runs.csv, fixed_targets.csv, fixed_baseline.csv, fixed_guarantees.csv),
from the files of this directory:

    python results/arbiter63/arbiter63_csv_rows.py results/arbiter63      # prints the four blocks of CSV rows

  runs.tsv      per run, trace and learner: status, final specs (Found), preferred, merged, RQ1 class, time to the first
                valid solution (scripts/arbiter_rows63.py). ILASP: every column. FastLAS: the merges did not finish, so
                preferred, merged and class are empty there.
  classes/      the FastLAS class of every run, decided exactly without the merges (classes/README.md): classes.tsv.
  stage1/       per FastLAS search, the stage 0 and stage 1 lines of filter_then_merge.py (Preferred of FastLAS): runs 1
                and 2 from the post-processing lanes, runs 3 to 5 from scripts/stage1_only.py (stages 0 and 1 only).
  table13.tsv   per trace and learner over Phi_l: removes, degrades (strict: not equivalent to the original formula),
                outside (strict), and the textual counts (scripts/arbiter_rows63.py with the semantic classes of
                scripts/sem63arb.py; for Arbiter ILASP |Phi_l| is 234 both semantically and textually).
  degrades.tsv  per trace: min and max of the guarantees the trivial solutions remove, of how many.

A FastLAS run keeps an empty merged column: its search found solutions, its merge did not finish (the dagger of the paper's
tables); its class is that of classes/classes.tsv. Status OOM (run 5, trace 4, ILASP: stopped at 48 GiB after 3,502 s,
its 170 solutions post-processed as usual) is written rc=1, as fixed_runs.csv records running out of memory.
"""
import csv, re, sys

D = sys.argv[1]
CLASS = {"failure": "F", "success": "S", "better or equivalent": "B", "overshoot": "O"}
runs = list(csv.DictReader(open(f"{D}/runs.tsv"), delimiter="\t"))
# FastLAS classes per run, decided without the merges (classes/README.md)
fcls = {(r["run"], r["trace"]): r["class"] for r in csv.DictReader(open(f"{D}/classes/classes.tsv"), delimiter="\t")}
t13 = {(r["trace"], r["learner"]): r for r in csv.DictReader(open(f"{D}/table13.tsv"), delimiter="\t")}
deg = {r["trace"]: r for r in csv.DictReader(open(f"{D}/degrades.tsv"), delimiter="\t")}


def stage1(run, trace):
    text = open(f"{D}/stage1/run{run}_trivial_arbiter_{trace}_fastlas.txt").read()
    return re.search(r"filterPreferred\s+(\d+)", text).group(1), re.search(r"final specs on disk\s+(\d+)", text).group(1)


print("# fixed_runs.csv")
for r in sorted(runs, key=lambda r: (int(r["trace"]), r["learner"], int(r["run"]))):
    status = "rc=1" if r["status"] == "OOM" else r["status"]
    if r["learner"] == "fastlas":
        preferred, on_disk = stage1(r["run"], r["trace"])
        assert on_disk == r["final_specs"], (r, on_disk)
        merged, cls = "", fcls[(r["run"], r["trace"])]
        assert cls in ("S", "B", "O", "F"), (r, cls)
    else:
        preferred, merged, cls = r["preferred"], r["merged"], CLASS[r["rq1_class"]]
    print(",".join(["trivial", "arbiter", r["trace"], r["learner"], r["run"], status, r["valid_found"] or r["final_specs"],
                    preferred, merged, cls, "", r["first_valid_s"]]))
print("# fixed_targets.csv")
for t in range(5):
    for learner in ("fastlas", "ilasp"):
        # the start is spec_0 of the trace's trivial solutions, which removes guarantee3_1 (1 of 4)
        print(f"trivial,arbiter,{t},{learner},1,{deg[str(t)]['total']}")
print("# fixed_baseline.csv")
for t in range(5):
    d = deg[str(t)]
    print(f"arbiter,{t},trivial,,{d['min']},{d['max']},{d['total']}")
print("# fixed_guarantees.csv")
for t in range(5):
    for learner in ("fastlas", "ilasp"):
        g = t13[(str(t), learner)]
        if not int(g["n_phi_l"] or 0):
            print(f"arbiter,{t},trivial,{learner},,,,,,,,,,,,")
            continue
        n = g["n_phi_l"]
        print(",".join(["arbiter", str(t), "trivial", learner, n, n, g["r_min"], g["r_max"], g["d_strict_min"],
                        g["d_strict_max"], g["outside_strict"], g["d_min"], g["d_max"], g["outside"],
                        g["outside_strict"], g["outside"]]))
