"""
6.3 counts up to SEMANTIC equivalence (thesis session 10 Dec, Tibi). For one 6.3 search (worker) or all (driver):
  merged specifications per run = preferred_merged_specs/*.spectra of every run with ftm rc 0 (runs626.ftm_result_path,
  as fixed_runs.csv's merged and bench63.py), minus the non-initial ones (audit/ini_check.jsonl, group 6.3);
  two specifications are equivalent iff their assumption sets are equivalent and their guarantee sets are equivalent
  (truncated semantics), each direction asked with the whole set on the left: root_comparison.set_implies_by_roots, as
  scripts/compare_roots.py asks it, in process (cmp_626_all/gar_rel.py's gar_relation, validated 300/300 against
  compare_roots, and the same for the assumptions); identical formula sets are equal without a check;
  classes: textual duplicates (same assumption and guarantee formula sets) collapsed first; then each specification is
  compared with one representative per class (first fit; equivalence is transitive);
  per search: Phi_l = classes over the union of the five runs (per-run class representatives merged the same way).
Writes <outdir>/<id>.json per search. Driver: python3 sem63.py drive <fixed_runs.csv> <outdir> <workers>
Worker: python3 sem63.py one <id> <outdir>       (cwd: artifact code/ at c80ad7f, environment sourced)
"""
import glob, json, os, subprocess, sys, time
T = "/vol/bitbucket/tg4018"
Q = f"{T}/cmp_626_all"


def one(rid, outdir):
    sys.path.insert(0, os.getcwd()); sys.path.insert(0, Q)
    import runs626 as R
    from spec_repair.diagnosis import root_comparison
    from spec_repair.diagnosis.reduced_comparison import translate_and_simplify
    from spec_repair.ltl_types import GR1FormulaType as FT
    from spec_repair.model.spectra_specification import SpectraSpecification
    noini = {json.loads(l)["spec"] for l in open(f"{Q}/audit/ini_check.jsonl")
             if json.loads(l)["fail"] and json.loads(l)["group"] == "6.3"}
    tr, stats = {}, {"checks": 0, "check_seconds": 0.0, "max_check_seconds": 0.0, "slow_checks": []}

    def translated(fs):
        miss = [f for f in fs if f not in tr]
        if miss:
            tr.update(zip(miss, translate_and_simplify(miss)))
        return [tr[f] for f in fs]

    def implies(a, b):
        af = [(f"x{i}", s, t) for i, (s, t) in enumerate(zip(a, translated(a)))]
        bf = [(f"x{i}", s, t) for i, (s, t) in enumerate(zip(b, translated(b)))]
        return root_comparison.set_implies_by_roots(af, bf, lambda p: None).holds

    def equivalent(x, y):
        """x, y: (asm tuple, gar tuple); both types, both directions."""
        t0 = time.time()
        stats["checks"] += 1
        ok = True
        for k in (0, 1):
            if set(x[k]) != set(y[k]) and not (implies(list(x[k]), list(y[k])) and implies(list(y[k]), list(x[k]))):
                ok = False
                break
        dt = time.time() - t0
        stats["check_seconds"] += dt
        stats["max_check_seconds"] = max(stats["max_check_seconds"], dt)
        if dt > 3600:
            stats["slow_checks"].append(round(dt))
        return ok

    def sets(p):
        df = SpectraSpecification.from_file(p)._formulas_df
        f = lambda kind: tuple(sorted(x.to_str(formatter=x.spot_formatter) for x in df[df["type"] == kind]["formula"]))
        return (f(FT.ASM), f(FT.GAR))

    def classes(items):
        """items: [(path, sets)] -> [{rep, rep_sets, members}] (textual duplicates first, then semantic first fit)"""
        by_text = {}
        for p, s in items:
            by_text.setdefault((frozenset(s[0]), frozenset(s[1])), []).append((p, s))
        out = []
        for group in by_text.values():
            p, s = group[0]
            for c in out:
                if equivalent(c["rep_sets"], s):
                    c["members"] += [g[0] for g in group]
                    break
            else:
                out.append({"rep": p, "rep_sets": s, "members": [g[0] for g in group]})
        return out

    t_start = time.time()
    runs, union = {}, []
    for k in range(1, 6):
        fr = R.ftm_result_path(k, rid)
        res = json.load(open(fr)) if os.path.exists(fr) else None
        if not (res and res.get("rc") == 0):
            continue
        ps = [p for p in sorted(glob.glob(f"{res['dir']}/preferred_merged_specs/*.spectra")) if p not in noini]
        items = [(p, sets(p)) for p in ps]
        cl = classes(items)
        runs[k] = {"dir": res["dir"], "merged": len(ps), "textual": len({(frozenset(s[0]), frozenset(s[1])) for _, s in items}),
                   "semantic": len(cl), "merge_line": res.get("merge_line", ""), "preferred": res.get("preferred"),
                   "learned": res.get("learned"), "classes": [{"rep": c["rep"], "members": c["members"]} for c in cl]}
        union += [(c["rep"], c["rep_sets"], c["members"]) for c in cl]
    # Phi_l: merge the per-run classes through their representatives
    phi = []
    for p, s, mem in union:
        for c in phi:
            if equivalent(c["rep_sets"], s):
                c["members"] += mem
                break
        else:
            phi.append({"rep": p, "rep_sets": s, "members": list(mem)})
    text_union = set()
    for k, r in runs.items():
        for c in r["classes"]:
            for m in c["members"]:
                text_union.add(m)
    out = {"id": rid, "runs": runs, "phi_l_semantic": len(phi),
           "phi_l_textual_guarantee_sets": None,
           "phi_l_classes": [{"rep": c["rep"], "members": c["members"]} for c in phi],
           "start_asm_sets": sorted({"|".join(c["rep_sets"][0]) for c in phi}),
           "stats": stats, "seconds": round(time.time() - t_start, 1)}
    json.dump(out, open(f"{outdir}/{rid}.json", "w"), indent=1)
    print(rid, {k: (r["merged"], r["textual"], r["semantic"]) for k, r in runs.items()}, "phi_l", len(phi),
          "checks", stats["checks"], f"{out['seconds']}s", flush=True)


def drive(runs_csv, outdir, workers):
    import csv
    from concurrent.futures import ThreadPoolExecutor
    ids = sorted({f"{r['kind']}_{r['case']}_{r['trace']}_{r['learner']}" for r in csv.DictReader(open(runs_csv))})
    todo = [i for i in ids if not os.path.exists(f"{outdir}/{i}.json")]
    # biggest first (Phi_l from bench63.json), so the long ones start early
    b = json.load(open(f"{Q}/bench63.json"))
    todo.sort(key=lambda i: -b.get("|".join([i.split("_", 1)[0]] + i.split("_", 1)[1].rsplit("_", 2)), {}).get("phi_l", 0))

    def run(i):
        subprocess.run([sys.executable, os.path.abspath(__file__), "one", i, outdir],
                       stdout=open(f"{outdir}/{i}.log", "w"), stderr=subprocess.STDOUT)
    with ThreadPoolExecutor(int(workers)) as ex:
        list(ex.map(run, todo))
    print("all done", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        one(sys.argv[2], sys.argv[3])
    else:
        drive(*sys.argv[2:5])
