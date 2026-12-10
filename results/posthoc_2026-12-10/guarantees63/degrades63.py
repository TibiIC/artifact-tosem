"""
Read-only (thesis session 10 Dec, Degrades column of tab:comparisons / tab:comparisons_ga): per 6.3 trivial-start
benchmark, the min and max number of original guarantees removed or degraded by its trivial solutions (the published
baseline set), with the total. trivialGD only removes, so removed = original guarantee names absent from the solution:
  non-ColorSort: paper_rows_2026-12-04/timing_2026-12-09/triv_keep_all.tsv (R9 minus non-initial; Lift lift544),
    n_removing / numt and removed_sets (names without spaces);
  ColorSort: exp_2026-12-08_fixed_cs/degrades/t{0,1,3,4}.txt (punch_2026-12-08) and t2_r9_noini.txt (R9 minus spec_7-10),
    degrades.py, semantic per full guarantee name (as paper_inputs.py baseline_change).
start_spec0: the published Degrades of the start (spec_0) from cmp_626_all/paper_inputs.md.
    python3 degrades63.py > degrades63.tsv
"""
import csv, re
T = "/vol/bitbucket/tg4018"
CS3 = f"{T}/cmp_2026-12-02/code/input-files/case-studies/spectra/case_study_3"
CS3L = f"{T}/exp_2026-12-02_lift_r1/SpecRepair/input-files/case-studies/spectra/case_study_3"
BENCH = [("colorsort", t) for t in range(5)] + [("gyro", t) for t in range(5)] + [("lift", 1), ("lift", 4), ("minepump", 1),
         ("minepump", 3), ("minepump_liveness", 0), ("minepump_liveness", 2), ("minepump_liveness", 4), ("pcar", 0),
         ("pcar", 2), ("pcar", 3), ("traffic_single", 1), ("traffic_single", 3)]
GRE = re.compile(r"^\s*guarantee\s*--\s*(.+?)\s*\n\s*(.*?);", re.M | re.S)
def total(case):
    fs = GRE.findall(open(f"{CS3L if case == 'lift' else CS3}/{case}/original.spectra").read())
    ini = sum(1 for _, f in fs if not re.match(r"^(G|GF|F)\s*\(", f.strip()))
    return len(fs), ini
tk = {(r['case'], int(r["trace"])): r for r in csv.DictReader(open(f"{T}/paper_rows_2026-12-04/timing_2026-12-09/triv_keep_all.tsv"), delimiter="\t")}
print("case\ttrace\tstart\tmin\tmax\ttotal\tinitial_in_total\tn_trivial\tstart_spec0_published\tsource")
for case, t in BENCH:
    n, ini = total(case)
    if case == "colorsort":
        f = f"{T}/exp_2026-12-08_fixed_cs/degrades/" + ("t2_r9_noini.txt" if t == 2 else f"t{t}.txt")
        ks = [int(m[1]) + int(m[2]) for m in re.finditer(r": (\d+) removed, (\d+) degraded", open(f).read())]
        src = f.replace(T + "/", "")
    else:
        r = tk[(case, t)]
        sets = [len(s.split(",")) for s in r["removed_sets"].split(";") if s]
        ks = sets + ([0] if int(r["n_removing"]) < int(r["numt"]) else [])
        src = "paper_rows_2026-12-04/timing_2026-12-09/triv_keep_all.tsv " + r["trivial_dir"]
    print(f"{case}\t{t}\ttrivial\t{min(ks)}\t{max(ks)}\t{n}\t{ini}\t{len(ks) if case == 'colorsort' else tk[(case, t)]['numt']}\t1 removed, 0 degraded\t{src}")
