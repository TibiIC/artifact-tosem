"""
6.3 counts up to SEMANTIC equivalence, v2 (thesis session 10 Dec, Tibi): the same classes as sem63.py, faster.
Merged specifications per run, equivalence, the exact check and the classes are sem63.py's:
  merged = preferred_merged_specs/*.spectra of every run with ftm rc 0 (runs626.ftm_result_path), minus the non-initial
  ones; equivalent iff assumption sets and guarantee sets are both equivalent (truncated semantics), each direction with
  the whole set on the left (root_comparison.set_implies_by_roots, as compare_roots); textual duplicates collapsed first;
  first-fit classes against one representative per class; Phi_l = the classes over the five runs.
Added, exact (it only skips pairs that are certainly NOT equivalent):
  a pool of concrete words (every atom of the search set in every letter, the truncated path variable included); each
  guarantee set's acceptance of each pool word under D(.) (each formula as compare_roots translates it, wrapped by
  within_domain, translated with spot "low"/"any" as root_comparison.rejecting does; a set accepts iff every formula
  does). Equivalent guarantee sets accept exactly the same words, so a pair whose acceptance differs on any pool word is
  not equivalent and is not checked. Every failed exact check adds its witness word (made concrete over the search's
  atoms) to the pool. Assumption sets are compared textually first and exactly if they differ (no filter).
  The union over the runs collapses textual duplicates across runs before comparing.
    python3 sem63v2.py one <id> <outdir> | drive <fixed_runs.csv> <outdir> <workers> [<id> ...]
    (cwd: artifact code/ at c80ad7f, environment sourced)
"""
import glob, json, os, subprocess, sys, time
T = "/vol/bitbucket/tg4018"
Q = f"{T}/cmp_626_all"


def one(rid, outdir):
    sys.path.insert(0, os.getcwd()); sys.path.insert(0, Q)
    import spot
    import runs626 as R
    from spec_repair.diagnosis import root_comparison as RC
    from spec_repair.diagnosis.reduced_comparison import translate_and_simplify
    from spec_repair.ltl_types import GR1FormulaType as FT
    from spec_repair.model.spectra_specification import SpectraSpecification
    from spec_repair.util.path_semantics import current_semantics
    sem = current_semantics()
    noini = {json.loads(l)["spec"] for l in open(f"{Q}/audit/ini_check.jsonl")
             if json.loads(l)["fail"] and json.loads(l)["group"] == "6.3"}
    tr = {}
    stats = {"checks": 0, "check_seconds": 0.0, "max_check_seconds": 0.0, "slow_checks": [], "filtered_pairs": 0,
             "pool_words": 0}
    t_start = time.time()

    def translated(fs):
        miss = [f for f in fs if f not in tr]
        if miss:
            tr.update(zip(miss, translate_and_simplify(miss)))
        return [tr[f] for f in fs]

    def triples(fs):
        return [(f"x{i}", s, t) for i, (s, t) in enumerate(zip(fs, translated(fs)))]

    def sets(p):
        df = SpectraSpecification.from_file(p)._formulas_df
        f = lambda kind: tuple(sorted(x.to_str(formatter=x.spot_formatter) for x in df[df["type"] == kind]["formula"]))
        return (f(FT.ASM), f(FT.GAR))

    # ---- word pool and acceptance (guarantees) ----
    pool, names = [], None
    aut, acc = {}, {}

    def formula_aut(s):
        if s not in aut:
            aut[s] = spot.translate(sem.within_domain(translated([s])[0]), "low", "any")
        return aut[s]

    def accepts(s, wi):
        k = (s, wi)
        if k not in acc:
            a = formula_aut(s)
            acc[k] = a.intersects(spot.parse_word(pool[wi], a.get_dict()).as_automaton())
        return acc[k]

    def sig(gar, upto):
        return tuple(all(accepts(s, wi) for s in gar) for wi in range(upto))

    def add_word(w):
        if w:
            pool.append(RC.concrete(w, names)); stats["pool_words"] += 1

    def equivalent(x, y):
        """exact; on a failed guarantee check, the witness joins the pool"""
        t0 = time.time()
        stats["checks"] += 1
        ok = True
        for k in (0, 1):
            if set(x[k]) == set(y[k]):
                continue
            a, b = triples(list(x[k])), triples(list(y[k]))
            for l, r in ((a, b), (b, a)):
                res = RC.set_implies_by_roots(l, r, lambda p: None)
                if not res.holds:
                    if k == 1 and res.pieces and res.pieces[-1].witness:
                        add_word(res.pieces[-1].witness)
                    ok = False
                    break
            if not ok:
                break
        dt = time.time() - t0
        stats["check_seconds"] += dt
        stats["max_check_seconds"] = max(stats["max_check_seconds"], dt)
        if dt > 3600:
            stats["slow_checks"].append(round(dt))
        return ok

    def classes(items, progress=""):
        """items: [(path, sets, members)] -> [{rep, rep_sets, members}]"""
        by_text = {}
        for p, s, mem in items:
            by_text.setdefault((frozenset(s[0]), frozenset(s[1])), []).append((p, s, mem))
        out = []
        for gi, group in enumerate(by_text.values()):
            if gi % 25 == 0:
                print(f"PROGRESS {progress} {gi}/{len(by_text)} textual, {len(out)} classes, {stats['checks']} checks, "
                      f"{stats['filtered_pairs']} filtered, pool {len(pool)}, {time.time() - t_start:.0f}s", flush=True)
            p, s, _ = group[0]
            mem = [m for g in group for m in g[2]]
            placed = False
            for c in out:
                if sig(s[1], len(pool)) != sig(c["rep_sets"][1], len(pool)):
                    stats["filtered_pairs"] += 1
                    continue
                if equivalent(c["rep_sets"], s):
                    c["members"] += mem
                    placed = True
                    break
            if not placed:
                out.append({"rep": p, "rep_sets": s, "members": mem})
        return out

    runs, union = {}, []
    allsets = {}
    for k in range(1, 6):
        fr = R.ftm_result_path(k, rid)
        res = json.load(open(fr)) if os.path.exists(fr) else None
        if not (res and res.get("rc") == 0):
            continue
        ps = [p for p in sorted(glob.glob(f"{res['dir']}/preferred_merged_specs/*.spectra")) if p not in noini]
        runs[k] = {"dir": res["dir"], "paths": ps, "merge_line": res.get("merge_line", ""),
                   "preferred": res.get("preferred"), "learned": res.get("learned")}
        for p in ps:
            allsets[p] = sets(p)
    # atoms of the whole search (and the truncated path variable), for concrete pool words
    fs = sorted({f for s in allsets.values() for part in s for f in part})
    names = RC.atoms(translated(fs) + [sem.within_domain("true")]) if fs else []
    for k, r in runs.items():
        cl = classes([(p, allsets[p], [p]) for p in r["paths"]], f"run {k}")
        r.update(merged=len(r["paths"]), textual=len({(frozenset(allsets[p][0]), frozenset(allsets[p][1])) for p in r["paths"]}),
                 semantic=len(cl), classes=[{"rep": c["rep"], "members": c["members"]} for c in cl])
        del r["paths"]
        union += [(c["rep"], c["rep_sets"], c["members"]) for c in cl]
    phi = classes(union, "union")
    out = {"id": rid, "runs": runs, "phi_l_semantic": len(phi),
           "phi_l_textual": len({(frozenset(s[0]), frozenset(s[1])) for s in allsets.values()}),
           "phi_l_classes": [{"rep": c["rep"], "members": c["members"]} for c in phi],
           "asm_sets": len({frozenset(s[0]) for s in allsets.values()}),
           "stats": stats, "seconds": round(time.time() - t_start, 1), "method": "sem63v2"}
    json.dump(out, open(f"{outdir}/{rid}.json", "w"), indent=1)
    print(rid, {k: (r["merged"], r["textual"], r["semantic"]) for k, r in runs.items()}, "phi_l", len(phi),
          "textual", out["phi_l_textual"], "checks", stats["checks"], "filtered", stats["filtered_pairs"],
          "pool", len(pool), f"{out['seconds']}s", flush=True)


def drive(runs_csv, outdir, workers, only=()):
    import csv
    from concurrent.futures import ThreadPoolExecutor
    ids = sorted({f"{r['kind']}_{r['case']}_{r['trace']}_{r['learner']}" for r in csv.DictReader(open(runs_csv))})
    todo = [i for i in ids if (not only or i in only) and not os.path.exists(f"{outdir}/{i}.json")]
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
        drive(sys.argv[2], sys.argv[3], sys.argv[4], set(sys.argv[5:]))
