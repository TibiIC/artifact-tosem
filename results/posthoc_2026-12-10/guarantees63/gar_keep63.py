"""
Read-only (thesis session 10 Dec, tab:comparisons_ga): per 6.3 search (start, case, trace, learner), whether EVERY /
NO / SOME learned solution keeps every original guarantee, possibly degraded, by guarantee name as in
triv_keep_all.py. Learned solutions exactly as cmp_626_all/bench63.py counts Phi_l: preferred_merged_specs/*.spectra
of every run whose ftm result has rc 0, minus the non-initial ones (audit/ini_check.jsonl, group 6.3), grouped by
the whitespace-normalised set of guarantee formulas (bench63's canon); n_phi_l = the number of such groups.
A learned guarantee name keeps original guarantee g if it is g or g followed by variant suffixes (_<k>, as written
by the merge and the weakening); the longest such g is taken. An original guarantee with no name keeping it is
removed. Names matching no original guarantee are listed (new_names).
start_removed: the removed set of every trivial solution of the trace (queue626.py's TRIV / TRIV_LIFT; ColorSort 0/1/3/4
have no Phi_l), or of Buckworth's B4 answer the search started from.
    python3 gar_keep63.py <fixed_runs.csv> <out.tsv>
"""
import collections, csv, glob, json, os, re, sys
Q = "/vol/bitbucket/tg4018/cmp_626_all"; sys.path.insert(0, Q)
import runs626 as R
T = "/vol/bitbucket/tg4018"
CS3 = f"{T}/cmp_2026-12-02/code/input-files/case-studies/spectra/case_study_3"
CS3L = f"{T}/exp_2026-12-02_lift_r1/SpecRepair/input-files/case-studies/spectra/case_study_3"
TRIV = f"{T}/exp_2026-11-26_r9/SpecRepair/tests/test_files/out/trivial_solutions/2026-11-26/all"
TRIV_LIFT = f"{T}/cmp_2026-12-02/data/lift544/trivial"
NOINI = set()
for l in open(f"{Q}/audit/ini_check.jsonl"):
    r = json.loads(l)
    if r["fail"] and r["group"] == "6.3":
        NOINI.add(r["spec"])
RE = re.compile(r"^\s*guarantee\s*--\s*\S+\s*\n(.*?);", re.M | re.S)
canon = lambda p: frozenset(re.sub(r"\s+", "", f) for f in RE.findall(open(p).read()))
gn = lambda p: re.findall(r"^\s*guarantee\s*--\s*(\S+)", open(p).read(), re.M)


def kept_by(names, G):
    """(original guarantees removed, names matching no original)"""
    kept, new = set(), set()
    for n in names:
        cands = [g for g in G if n == g or re.fullmatch(re.escape(g) + r"(_\d+)+", n)]
        if cands:
            kept.add(max(cands, key=len))
        else:
            new.add(n)
    return sorted(G - kept), sorted(new)


runs = collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[1])):
    runs[(r["kind"], r["case"], int(r["trace"]), r["learner"])].append(r)
cols = ["case", "trace", "start", "learner", "n_phi_l", "keep_all", "n_removing", "removed_sets", "new_names",
        "start_removed", "runs_with_result", "source_files"]
out = []
for (kind, case, t, L), rs in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0], kv[0][3])):
    G = set(gn(f"{CS3L if case == 'lift' else CS3}/{case}/original.spectra"))
    rid = f"{kind}_{case}_{t}_{L}"
    groups, dirs, n_res = {}, [], 0
    for k in range(1, 6):
        fr = R.ftm_result_path(k, rid)
        res = json.load(open(fr)) if os.path.exists(fr) else None
        if res and res.get("rc") == 0:
            n_res += 1
            dirs.append(f"{res['dir']}/preferred_merged_specs")
            for p in sorted(glob.glob(f"{res['dir']}/preferred_merged_specs/*.spectra")):
                if p not in NOINI:
                    groups.setdefault(canon(p), p)
    rem = {c: kept_by(gn(p), G) for c, p in groups.items()}
    n_rm = sum(1 for r_, _ in rem.values() if r_)
    keep = "--" if not groups else "all" if n_rm == 0 else "none" if n_rm == len(groups) else "some"
    rsets = collections.Counter(",".join(r_) for r_, _ in rem.values() if r_)
    new = sorted({n for _, nn in rem.values() for n in nn})
    if kind == "trivial":
        ss = sorted(glob.glob(f"{TRIV_LIFT if case == 'lift' else TRIV}/{case}_trace{t}/spec_*.spectra"))
    else:
        ss = [f"{T}/exp_2026-11-26_buckworth_b4/out/{case}_{t}_{'FastLAS' if L == 'fastlas' else 'ILASP'}/final.spectra"]
    starts = {os.path.basename(s) if kind == "trivial" else "B4": ",".join(kept_by(gn(s), G)[0]) or "(none)"
              for s in ss if os.path.exists(s)}
    out.append(dict(case=case, trace=t, start=kind, learner=L, n_phi_l=len(groups), keep_all=keep,
                    n_removing=n_rm if groups else "",
                    removed_sets=";".join(f"{k}x{v}" for k, v in sorted(rsets.items())),
                    new_names=",".join(new), start_removed=";".join(f"{k}:{v}" for k, v in sorted(starts.items())),
                    runs_with_result=n_res, source_files=" ".join(dirs)))
with open(sys.argv[2], "w") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t"); w.writeheader(); w.writerows(out)
b = json.load(open(f"{Q}/bench63.json"))
print("n_phi_l mismatches vs bench63.json:",
      [(r["start"], r["case"], r["trace"], r["learner"], r["n_phi_l"]) for r in out
       if b.get(f"{r['start']}|{r['case']}|{r['trace']}|{r['learner']}", {}).get("phi_l") != r["n_phi_l"]])
