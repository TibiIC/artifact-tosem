"""
Read-only (thesis session 10 Dec, Table 13 tab:comparisons_ga, approved by Tibi). Per 6.3 search (start, case, trace,
learner), over Phi_l selected exactly as gar_keep63.py / bench63.py (preferred_merged_specs of every run with ftm rc 0,
minus the non-initial ones, one representative per whitespace-normalised guarantee-formula set):
  R = original guarantees the learned solution REMOVES (no name g or g_<k>..., longest g, as gar_keep63.py);
  D = original guarantees it keeps in a DEGRADED form: kept, and at least one formula under its name (g or g_<k>...)
      differs, whitespace-normalised, from the original's formula as the run wrote it (the run's own
      intermediate.spectra = <start assumptions, original guarantees>, same serialiser as the learned files);
  of D, "with_original" = guarantees whose kept formulas include the original formula itself (textually), so the kept
      conjunction implies the original: textually degraded, but semantically not weaker if the other forms are
      weakenings of it (flagged, not checked);
  D_strict = D without those guarantees (changed_strict, outside_strict likewise);
  OUTSIDE = learned solutions that change (R or D) at least one guarantee that no baseline solution of the row changes.
Baseline changes: trivial start = union over all trivial solutions of the trace (published set: R9 minus non-initial,
Lift lift544; trivialGD only removes); Buckworth start = removed + not_eq of that learner's start
(cmp_626_all/audit/sel_theirs.jsonl, Lift 1 sel_lift1.jsonl = paper_inputs.py baseline_change, semantic).
    python3 table13.py <fixed_runs.csv> <out.tsv>
"""
import collections, csv, glob, json, os, re, sys
Q = "/vol/bitbucket/tg4018/cmp_626_all"; sys.path.insert(0, Q)
import runs626 as R
T = "/vol/bitbucket/tg4018"
TRIV = f"{T}/exp_2026-11-26_r9/SpecRepair/tests/test_files/out/trivial_solutions/2026-11-26/all"
TRIV_LIFT = f"{T}/cmp_2026-12-02/data/lift544/trivial"
NOINI_63, NOINI_TRIV = set(), set()
for l in open(f"{Q}/audit/ini_check.jsonl"):
    r = json.loads(l)
    if r["fail"] and r["group"] == "6.3":
        NOINI_63.add(r["spec"])
    if r["fail"] and r["group"] == "trivial":
        NOINI_TRIV.add(r["spec"].split("/all/", 1)[1])
GAR = re.compile(r"^\s*guarantee\s*--\s*(\S+)\s*\n(.*?);", re.M | re.S)
norm = lambda f: re.sub(r"\s+", "", f)
gars = lambda p: [(n, norm(f)) for n, f in GAR.findall(open(p).read())]
canon = lambda p: frozenset(f for _, f in gars(p))
SEL = {}
for f in ("sel_theirs.jsonl", "sel_lift1.jsonl"):
    for l in open(f"{Q}/audit/{f}"):
        r = json.loads(l)
        SEL[r["rid"]] = set(r["removed"]) | set(r["not_eq"])


def owner(n, G):
    c = [g for g in G if n == g or re.fullmatch(re.escape(g) + r"(_\d+)+", n)]
    return max(c, key=len) if c else None


runs = collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[1])):
    runs[(r["kind"], r["case"], int(r["trace"]), r["learner"])].append(r)
cols = ["case", "trace", "start", "learner", "n_phi_l", "r_min", "r_max", "d_min", "d_max", "changed_min", "changed_max",
        "outside", "with_original_solutions", "d_strict_min", "d_strict_max", "changed_strict_min", "changed_strict_max",
        "outside_strict", "baseline_changed", "unmatched_names", "orig_name_check", "source"]
out = []
for (kind, case, t, L), _ in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0], kv[0][3])):
    rid = f"{kind}_{case}_{t}_{L}"
    reps, dirs, inter = {}, [], None
    for k in range(1, 6):
        fr = R.ftm_result_path(k, rid)
        res = json.load(open(fr)) if os.path.exists(fr) else None
        if not (res and res.get("rc") == 0):
            continue
        dirs.append(f"{res['dir']}/preferred_merged_specs")
        for cand in (res.get("search_dir"), res["dir"]):
            if inter is None and cand and os.path.exists(f"{cand}/intermediate.spectra"):
                inter = f"{cand}/intermediate.spectra"
        for p in sorted(glob.glob(f"{res['dir']}/preferred_merged_specs/*.spectra")):
            if p not in NOINI_63:
                reps.setdefault(canon(p), p)
    if not reps:
        out.append(dict(case=case, trace=t, start=kind, learner=L, n_phi_l=0, source=""))
        continue
    orig = dict(gars(inter))
    G = set(orig)
    if kind == "trivial":
        base = set()
        for s in glob.glob(f"{TRIV_LIFT if case == 'lift' else TRIV}/{case}_trace{t}/spec_*.spectra"):
            if s.split("/all/", 1)[-1] in NOINI_TRIV:
                continue
            base |= G - {owner(n, G) for n, _ in gars(s)}
    else:
        base = SEL[rid]
    Rs, Ds, outside, with_orig, unmatched = [], [], 0, 0, set()
    D2s, outside2 = [], 0
    for c, p in reps.items():
        by = collections.defaultdict(list)
        for n, f in gars(p):
            g = owner(n, G)
            if g is None:
                unmatched.add(n)
            else:
                by[g].append(f)
        removed = G - set(by)
        degraded = {g for g, fs in by.items() if any(f != orig[g] for f in fs)}
        with_orig += any(orig[g] in by[g] for g in degraded)
        Rs.append(len(removed)); Ds.append(len(degraded))
        outside += bool((removed | degraded) - base)
        strict = {g for g in degraded if orig[g] not in by[g]}
        D2s.append(len(strict))
        outside2 += bool((removed | strict) - base)
    ch = [a + b for a, b in zip(Rs, Ds)]
    out.append(dict(case=case, trace=t, start=kind, learner=L, n_phi_l=len(reps), r_min=min(Rs), r_max=max(Rs),
                    d_min=min(Ds), d_max=max(Ds), changed_min=min(ch), changed_max=max(ch), outside=outside,
                    with_original_solutions=with_orig, d_strict_min=min(D2s), d_strict_max=max(D2s),
                    changed_strict_min=min(a + b for a, b in zip(Rs, D2s)),
                    changed_strict_max=max(a + b for a, b in zip(Rs, D2s)), outside_strict=outside2, baseline_changed=",".join(sorted(base)),
                    unmatched_names=",".join(sorted(unmatched)), orig_name_check=f"{len(G)} names from {inter}",
                    source=" ".join(dirs)))
with open(sys.argv[2], "w") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t"); w.writeheader(); w.writerows(out)
b = json.load(open(f"{Q}/bench63.json"))
print("n_phi_l mismatches vs bench63.json:",
      [(r["start"], r["case"], r["trace"], r["learner"], r["n_phi_l"]) for r in out
       if b.get(f"{r['start']}|{r['case']}|{r['trace']}|{r['learner']}", {}).get("phi_l") != r["n_phi_l"]])
