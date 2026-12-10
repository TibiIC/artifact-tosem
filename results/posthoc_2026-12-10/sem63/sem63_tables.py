"""
Tables from the 6.3 semantic recount (thesis session 10 Dec, Tibi), read-only over outv2/<id>.json (sem63v2.py):
  per_run.tsv     per search and run: preferred (merge inputs), learned, merge outputs, non-initial removed, merged,
                  textually distinct, semantic classes (MERGE line of the run's ftm result, as fixed_runs.csv);
  per_search.tsv  per search: Phi_l textual (assumption and guarantee formula sets, = bench63.json's phi_l), Phi_l
                  semantic, distinct assumption sets, exact checks, pairs skipped by the word pool, pool size, seconds;
  rd63_semantic.tsv  Table 13's R / D / OUTSIDE (table13.py's definitions, baselines and original names, unchanged)
                  over ONE representative per semantic Phi_l class: the member with the fewest formulas (assumptions +
                  guarantees; ties by path). rd_differ = classes whose members do not all have the same removed and
                  degraded guarantee sets (textual, table13's definition); outside_differ = classes whose members
                  disagree on OUTSIDE; the *_strict counterparts likewise.
    python3 sem63_tables.py <fixed_runs.csv> <outv2 dir> <out dir>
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
FORMULA = re.compile(r"^\s*(assumption|guarantee)\s*--", re.M)
norm = lambda f: re.sub(r"\s+", "", f)
gars = lambda p: [(n, norm(f)) for n, f in GAR.findall(open(p).read())]
n_formulas = lambda p: len(FORMULA.findall(open(p).read()))
SEL = {}
for f in ("sel_theirs.jsonl", "sel_lift1.jsonl"):
    for l in open(f"{Q}/audit/{f}"):
        r = json.loads(l)
        SEL[r["rid"]] = set(r["removed"]) | set(r["not_eq"])
MERGE = re.compile(r"inputs=(\d+) union_unrealisable=(\d+) trivial_gd_specs=(\d+) outputs=(\d+)")


def owner(n, G):
    c = [g for g in G if n == g or re.fullmatch(re.escape(g) + r"(_\d+)+", n)]
    return max(c, key=len) if c else None


runs_csv, OUTV2, OUT = sys.argv[1:4]
keys = sorted({(r["kind"], r["case"], int(r["trace"]), r["learner"]) for r in csv.DictReader(open(runs_csv))},
              key=lambda k: (k[1], k[2], k[0], k[3]))
per_run, per_search, rd = [], [], []
for kind, case, t, L in keys:
    rid = f"{kind}_{case}_{t}_{L}"
    d = json.load(open(f"{OUTV2}/{rid}.json"))
    st = d["stats"]
    per_search.append(dict(case=case, trace=t, start=kind, learner=L, runs=len(d["runs"]),
                           phi_l_textual=d["phi_l_textual"], phi_l_semantic=d["phi_l_semantic"], asm_sets=d["asm_sets"],
                           checks=st["checks"], filtered_pairs=st["filtered_pairs"], pool_words=st["pool_words"],
                           check_seconds=round(st["check_seconds"], 1), max_check_seconds=round(st["max_check_seconds"], 1),
                           seconds=d["seconds"]))
    inter = None
    for k, r in sorted(d["runs"].items(), key=lambda kv: int(kv[0])):
        m = MERGE.search(r.get("merge_line") or "")
        outputs = int(m.group(4)) if m else None
        per_run.append(dict(case=case, trace=t, start=kind, learner=L, run=k, learned=r["learned"],
                            preferred=r["preferred"], merge_inputs=m.group(1) if m else "",
                            union_unrealisable=m.group(2) if m else "", merge_outputs=outputs if m else "",
                            non_initial_removed=outputs - r["merged"] if m else "", merged=r["merged"],
                            textual=r["textual"], semantic=r["semantic"], dir=r["dir"]))
        res = json.load(open(R.ftm_result_path(int(k), rid)))
        for cand in (res.get("search_dir"), res["dir"]):
            if inter is None and cand and os.path.exists(f"{cand}/intermediate.spectra"):
                inter = f"{cand}/intermediate.spectra"
    if not d["phi_l_classes"]:
        rd.append(dict(case=case, trace=t, start=kind, learner=L, n_phi_l_semantic=0, n_phi_l_textual=0))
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

    def changes(p):
        by = collections.defaultdict(list)
        for n, f in gars(p):
            g = owner(n, G)
            if g is not None:
                by[g].append(f)
        removed = frozenset(G - set(by))
        degraded = frozenset(g for g, fs in by.items() if any(f != orig[g] for f in fs))
        strict = frozenset(g for g in degraded if orig[g] not in by[g])
        return removed, degraded, strict, any(orig[g] in by[g] for g in degraded)

    Rs, Ds, D2s, outside, outside2, with_orig = [], [], [], 0, 0, 0
    rd_differ = rd_strict_differ = out_differ = out_strict_differ = 0
    multi = 0
    for c in d["phi_l_classes"]:
        mem = sorted(c["members"], key=lambda p: (n_formulas(p), p))
        ch = {p: changes(p) for p in mem}
        rem, deg, strict, wo = ch[mem[0]]
        Rs.append(len(rem)); Ds.append(len(deg)); D2s.append(len(strict)); with_orig += wo
        outside += bool((rem | deg) - base)
        outside2 += bool((rem | strict) - base)
        multi += len(mem) > 1
        rd_differ += len({(x[0], x[1]) for x in ch.values()}) > 1
        rd_strict_differ += len({(x[0], x[2]) for x in ch.values()}) > 1
        out_differ += len({bool((x[0] | x[1]) - base) for x in ch.values()}) > 1
        out_strict_differ += len({bool((x[0] | x[2]) - base) for x in ch.values()}) > 1
    chg = [a + b for a, b in zip(Rs, Ds)]
    chg2 = [a + b for a, b in zip(Rs, D2s)]
    rd.append(dict(case=case, trace=t, start=kind, learner=L, n_phi_l_semantic=len(d["phi_l_classes"]),
                   n_phi_l_textual=d["phi_l_textual"], classes_with_several_members=multi,
                   r_min=min(Rs), r_max=max(Rs), d_min=min(Ds), d_max=max(Ds), changed_min=min(chg), changed_max=max(chg),
                   outside=outside, with_original_solutions=with_orig, d_strict_min=min(D2s), d_strict_max=max(D2s),
                   changed_strict_min=min(chg2), changed_strict_max=max(chg2), outside_strict=outside2,
                   rd_differ=rd_differ, rd_strict_differ=rd_strict_differ, outside_differ=out_differ,
                   outside_strict_differ=out_strict_differ, baseline_changed=",".join(sorted(base)),
                   orig_name_check=f"{len(G)} names from {inter}"))


def write(name, rows):
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(f"{OUT}/{name}", "w") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t"); w.writeheader(); w.writerows(rows)


write("per_run.tsv", per_run); write("per_search.tsv", per_search); write("rd63_semantic.tsv", rd)
b = json.load(open(f"{Q}/bench63.json"))
print("phi_l_textual vs bench63.json mismatches:",
      [(r["start"], r["case"], r["trace"], r["learner"], r["phi_l_textual"]) for r in per_search
       if b.get(f"{r['start']}|{r['case']}|{r['trace']}|{r['learner']}", {}).get("phi_l") != r["phi_l_textual"]])
print("searches", len(per_search), "runs", len(per_run), "checks", sum(r["checks"] for r in per_search),
      "seconds", round(sum(r["seconds"] for r in per_search), 1))
