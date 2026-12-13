"""
Arbiter wave B, why the RQ1 class is what it is (thesis session 11 Dec; read-only). Per search (trace, learner) and run,
over the merged solutions (preferred_merged_specs), per original guarantee g of the start (intermediate.spectra):
  kept      some guarantee owned by g (table13.py's owner(): g itself or g_<n>[_<n>...]) has g's original formula text
  degraded  g has owned guarantees, none with the original text (only degraded forms remain)
  removed   g owns no guarantee in the solution
(text after removing whitespace, as table13.py). Per trivial solution of the trace: the guarantees it removes. From
compare.jsonl (compare_fixed e3dc1e59, exact compare_roots on guarantees): per trivial spec, how many merged solutions are
preferred to it (gar "<"), equivalent ("="), worse (">") or incomparable ("||").
    python3 gexplain63.py <learner> <out.json>
"""
import collections, glob, json, os, re, sys
A = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter"
F = f"{A}/fixed"
TRIV = f"{A}/base/art/code/tests/test_files/out/trivial_solutions/punch_2026-12-10/all"
GAR = re.compile(r"^\s*guarantee\s*--\s*(\S+)\s*\n(.*?);", re.M | re.S)
norm = lambda f: re.sub(r"\s+", "", f)
gars = lambda p: [(n, norm(f)) for n, f in GAR.findall(open(p).read())]


def owner(n, G):
    c = [g for g in G if n == g or re.fullmatch(re.escape(g) + r"(_\d+)+", n)]
    return max(c, key=len) if c else None


L, OUTF = sys.argv[1], sys.argv[2]
res = {}
for t in range(5):
    triv = {os.path.basename(s): s for s in sorted(glob.glob(f"{TRIV}/arbiter_trace{t}/spec_*.spectra"))}
    row = {"runs": {}}
    for k in range(1, 6):
        d = f"{F}/out/run{k}_trivial_arbiter_{t}_{L}"
        merged = sorted(glob.glob(f"{d}/preferred_merged_specs/*.spectra"))
        if not merged or not os.path.exists(f"{d}/compare.jsonl"):
            continue
        orig = dict(gars(f"{d}/intermediate.spectra")); G = sorted(orig)
        if "trivial_removes" not in row:
            row["original"] = orig
            row["trivial_removes"] = {n: sorted(set(G) - {owner(m, G) for m, _ in gars(s)}) for n, s in triv.items()}
        status = {g: collections.Counter() for g in G}
        combos = collections.Counter()
        for p in merged:
            by = collections.defaultdict(list)
            for n, f in gars(p):
                by[owner(n, G)].append(f)
            st = {g: "removed" if g not in by else "kept" if orig[g] in by[g] else "degraded" for g in G}
            for g in G:
                status[g][st[g]] += 1
            combos[" ".join(f"{g}:{st[g]}" for g in G)] += 1
        verd = {n: collections.Counter() for n in triv}
        for l in open(f"{d}/compare.jsonl"):
            r = json.loads(l)
            verd[os.path.basename(r["baseline"])][r["gar"]] += 1
        row["runs"][k] = {"merged": len(merged), "per_guarantee": {g: dict(c) for g, c in status.items()},
                          "combinations": dict(combos.most_common()), "vs_trivial": {n: dict(c) for n, c in verd.items()},
                          "class": open(f"{d}/compare.log").read().strip().splitlines()[-1]}
    res[t] = row
json.dump(res, open(OUTF, "w"), indent=1)
for t, row in res.items():
    print(f"trace {t}: trivial removes {row.get('trivial_removes')}")
    for k, r in row["runs"].items():
        print(f"  run {k}: merged {r['merged']}; per guarantee {r['per_guarantee']}; vs trivial {r['vs_trivial']}")
        for c, n in list(r["combinations"].items())[:6]:
            print(f"      {n:4d}  {c}")
