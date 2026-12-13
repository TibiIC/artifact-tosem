"""
Truncated vs infinite-trace semantics over the journal's failures (thesis session 11 Dec; read-only): step 1, the pairs.
Writes <out>/units.json (one unit = one class cell: learned list, baseline list, preference mode, journal class) and
<out>/pairs.jsonl (one line per (learned, baseline) pair, with the journal's recorded relations).

Rows
  62rq2  6.2 RQ2 failures (classes.csv rq2=failure): Phi_l = the merged solutions over the five runs, Phi_b = his distinct
         answers over his five runs that are solutions (phi[].solution); the RQ2 record build_final.py reads (later
         sources override earlier ones, GenBuf only from rq2_genbuf.jsonl). Mode "full": compare_reduced.preference of
         (asm, gar), as the record's pref.
  63rq2  6.3 RQ2 failures (theirs Gyro FastLAS 0-2), one unit per run; 63rq1 the 6.3 RQ1 better-or-equivalent searches
         (trivial Gyro 0-4 both learners, Lift 1/4 FastLAS), one unit per run. As paper_inputs.py run_cells/classes:
         merged = the run's merge (runs626.ftm_result_path) minus NOINI_63, baselines = the compared x minus NOINI_TRIV,
         pairs from cmp_626_all/results with the run's label; 63rq2 only against his answers whose assumptions equal the
         start's (Tibi 12-09, rq2_same_asm.py: fixed_runs class_g); mode "gar": GPREF of compare_roots' gar relation.
    python3 tvi_collect.py <out dir>
"""
import collections, csv, glob, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
T = "/vol/bitbucket/tg4018"
Q = f"{T}/cmp_626_all"
sys.path.insert(0, Q); sys.path.insert(0, f"{T}/rq2_lab")
import runs626 as RR  # noqa: E402
from classify import classify  # noqa: E402
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
DATA = f"{T}/cmp_2026-12-02/data"
HERE = f"{T}/paper_rows_2026-12-04"
G = f"{T}/genbuf_roots"
MAC = re.compile(r"^/private/tmp/.*?/scratchpad/")


def lab(p):
    if not MAC.match(p):
        return p
    rest = MAC.sub("", p)
    m = re.match(r"lift544/bw/r(\d)/(.*)$", rest)     # his corrected-Lift runs (the Mac copy of 12-02 is gone)
    if m:
        q = f"{T}/exp_2026-12-02_buckworth_lift_r{m.group(1)}/{m.group(2)}"
        if os.path.exists(q):
            return q
    for base in (DATA, f"{T}/rq2_lab"):
        if os.path.exists(f"{base}/{rest}"):
            return f"{base}/{rest}"
    raise FileNotFoundError(p)


units, pairs = [], []
# ---- 6.2 RQ2
fails = [r for r in csv.DictReader(open(f"{HERE}/out/classes.csv")) if r["rq2"] == "failure"]
rq2 = {}
for path in (f"{T}/rq2_lab/buckworth_phi.jsonl", f"{HERE}/lift544/buckworth_phi.jsonl", f"{G}/rq2_genbuf.jsonl",
             f"{G}/rq2_roots_amba.jsonl", f"{G}/rq2_roots_amba_symfb.jsonl", f"{G}/rq2_roots_colorsort.jsonl"):
    for line in open(path) if os.path.exists(path) else []:
        r = json.loads(line)
        if r["key"].startswith("genbuf|") and path != f"{G}/rq2_genbuf.jsonl":
            continue
        r["_src"] = path
        rq2[r["key"]] = r
for f in fails:
    key = f"{f['case']}|{f['trace']}|{f['learner']}"
    r = rq2[key]
    sols = [lab(p["answer"]) for p in r["phi"] if p["solution"]]
    ours = sorted({lab(v["ours"]) for v in r["rq2"]})
    rel = {}
    for v in r["rq2"]:
        o, x = lab(v["ours"]), lab(v["theirs"])
        if x in sols:
            pairs.append(dict(row="62rq2", unit=key, ours=o, base=x, base_theirs=True, mode="full",
                              j_asm=v["asm"], j_gar=v["gar"], j_pref=v["pref"]))
            rel[(o, x)] = v["pref"]
    cl = classify(ours, sols, rel)
    units.append(dict(row="62rq2", unit=key, mode="full", ours=ours, base=sols, journal_class=r["rq2_class"],
                      recomputed_class=cl, src=r["_src"], phi_l_record=r["phi_l"]))
    print(key, len(ours), len(sols), r["rq2_class"], cl, flush=True)

# ---- 6.3
want = {"rq2": [f"theirs_gyro_{t}_fastlas" for t in range(3)],
        "rq1": [f"trivial_gyro_{t}_{L}" for t in range(5) for L in ("fastlas", "ilasp")] +
               ["trivial_lift_1_fastlas", "trivial_lift_4_fastlas"]}
NOINI = [json.loads(l) for l in open(f"{Q}/audit/ini_check.jsonl")]
NOINI_63 = {r["spec"] for r in NOINI if r["fail"] and r["group"] == "6.3"}
NOINI_TRIV = {r["spec"].split("/all/", 1)[1] for r in NOINI if r["fail"] and r["group"] == "trivial"}
noini_x = lambda x: "/all/" in x and x.split("/all/", 1)[1] in NOINI_TRIV
rids = {i for v in want.values() for i in v}
names = [n for n in os.listdir(f"{Q}/results") if n.endswith(".json")]


def read(n):
    try:
        r = json.load(open(f"{Q}/results/{n}"))
    except (OSError, ValueError):
        return None
    k = r["key"].split("|")
    return r if k[1] in rids else None


with ThreadPoolExecutor(32) as ex:
    recs = [r for r in ex.map(read, names, chunksize=64) if r]
print("6.3 result records for the targets:", len(recs), "of", len(names), flush=True)
by = collections.defaultdict(dict)
for r in recs:
    rq, rid, run, m, x = r["key"].split("|")
    if r.get("result"):
        by[(run, rq, rid)][(m, x)] = r
fixed = {(r["kind"], r["case"], r["trace"], r["learner"], r["run"]): r["class_g"]
         for r in csv.DictReader(open(f"{Q}/fixed_runs_2026-12-09.csv"))}
ASM = json.load(open(f"{Q}/asm_check.json"))["buckworth"]
GPREF = {"<": "left", "=": "equiv", ">": "right", "||": "incomparable"}
ABBR = {"S": "success", "B": "better or equivalent", "O": "overshoot", "F": "failure", "--": "--"}
for rq, ids in want.items():
    for rid in ids:
        for k in range(1, 6):
            fj = RR.ftm_result_path(k, rid)
            fr = json.load(open(fj)) if os.path.exists(fj) else None
            unit = f"{rid}|run{k}"
            if not fr or fr.get("rc") != 0:
                units.append(dict(row=f"63{rq}", unit=unit, mode="gar", ours=[], base=[], journal_class="no merge"))
                continue
            ms = sorted(os.path.basename(p) for p in glob.glob(f"{fr['dir']}/preferred_merged_specs/*.spectra")
                        if p not in NOINI_63)
            got = {kk: v for kk, v in by.get((RR.label(k, rid), rq, rid), {}).items() if kk[0] in ms and not noini_x(kk[1])}
            if rq == "rq2":   # Tibi 12-09 (rq2_same_asm.py): only his answers with the start's assumptions (asm_check.json "=")
                case_, t_, L_ = rid.split("_", 1)[1].rsplit("_", 2)
                same = {os.path.realpath(r["answer"]) for r in ASM[f"{case_}|{t_}|{L_}"]["phi_b_solutions"]
                        if r["asm_start_vs_answer"] == "="}
                got = {kk: v for kk, v in got.items() if os.path.realpath(kk[1]) in same}
            xs = sorted({x for _, x in got})
            if len(got) != len(ms) * len(xs):
                print("INCOMPLETE", unit, len(got), len(ms), len(xs), flush=True)
            rel = {kk: GPREF[v["result"]["gar"]] for kk, v in got.items()}
            cl = classify(ms, xs, rel)
            kind, case, t, L = rid.split("_", 1)[0], *rid.split("_", 1)[1].rsplit("_", 2)
            jc = ABBR.get(fixed.get((kind, case, t, L, str(k))), fixed.get((kind, case, t, L, str(k))))
            ours, base = sorted({v["result"]["left"] for v in got.values()}), sorted({v["result"]["right"] for v in got.values()})
            for (m, x), v in got.items():
                pairs.append(dict(row=f"63{rq}", unit=unit, ours=v["result"]["left"], base=v["result"]["right"],
                                  base_theirs=bool(v.get("right_theirs")), mode="gar",
                                  j_asm=v["result"]["asm"], j_gar=v["result"]["gar"], j_pref=GPREF[v["result"]["gar"]]))
            units.append(dict(row=f"63{rq}", unit=unit, mode="gar", ours=ours, base=base, journal_class=jc,
                              recomputed_class=cl, label=RR.label(k, rid), merge_dir=fr["dir"]))
            print(unit, len(ms), len(xs), jc, cl, flush=True)
json.dump(units, open(f"{OUT}/units.json", "w"), indent=1)
with open(f"{OUT}/pairs.jsonl", "w") as f:
    for p in pairs:
        f.write(json.dumps(p) + "\n")
print("units", len(units), "pairs", len(pairs), "mismatching recomputed classes:",
      [(u["unit"], u["journal_class"], u.get("recomputed_class")) for u in units if u.get("recomputed_class") != u["journal_class"]])
