"""
Read-only (thesis session 10 Dec, redesigned Table 11 tab:comparisons, Section 6.2 per benchmark). Every file is
parsed with the artifact's own parser (run from an artifact code/ directory at c80ad7f), names normalised to
alphanumerics and single underscores (ColorSort's "level (2)" vs the written "level_2_") and formula text (Spot form) come out identically for the original, the trivial
solutions and the learned solutions.
  TRIVIAL  the published baseline set (as triv_keep_all.py: R9 minus the non-initial ones, ColorSort 0/1/3/4 punch_2026-12-08,
           Lift lift544, GenBuf none): per solution, original assumptions / guarantees whose name is absent (trivialGD
           only removes); min-max; initial_removed = any trivial solution removes an initial (non-G) formula.
  OURS     per learner, Phi_l as build_final.py reads it (rq2_lab/phi_l.json, Lift lift544/phi_l.json, GenBuf
           genbuf_roots/phi_genbuf.json; one representative per class): per solution, assumptions DEGRADED strictly
           (kept under g or g_<k>..., at least one form differs from the original's Spot form, and the original form is
           not among them; removed assumptions counted too, column ours_a_removed_max), FORMS = formulas under the
           degraded assumptions; guarantees changed = removed + strictly degraded (expected 0).
  THEIRS   per learner, the solutions in Phi_b (rq2 records as build_final.py: rq2_lab/buckworth_phi.jsonl, Lift
           lift544, GenBuf genbuf_roots/rq2_genbuf.jsonl, ColorSort rq2_roots_colorsort.jsonl; AMBA FastLAS from the 9 Dec rerun
           rq2_amba_rerun_2026-12-10/rq2_amba_rerun.jsonl), read with scripts/compare_prior_work.from_their_file:
           per original name, removed = absent, degraded = not are_equivalent (truncated semantics, per formula, as
           paper_inputs.py baseline_change); names of theirs not in the original are listed (extra).
    python3 table11.py <out.tsv>        (cwd: an artifact code/ directory at c80ad7f, its environment sourced)
"""
import collections, glob, json, os, re, runpy, sys
sys.path.insert(0, os.getcwd())
from spec_repair.model.spectra_specification import SpectraSpecification, are_equivalent  # noqa: E402
from spec_repair.ltl_types import GR1FormulaType as FT  # noqa: E402

T = "/vol/bitbucket/tg4018"
P = f"{T}/paper_rows_2026-12-04"
CMP, RQ2L, G = f"{T}/cmp_2026-12-02", f"{T}/rq2_lab", f"{T}/genbuf_roots"
DATA = f"{CMP}/data"
CS3 = f"{CMP}/code/input-files/case-studies/spectra/case_study_3"
CS3L = f"{T}/exp_2026-12-02_lift_r1/SpecRepair/input-files/case-studies/spectra/case_study_3"
R9 = f"{T}/exp_2026-11-26_r9/SpecRepair/tests/test_files/out/trivial_solutions/2026-11-26/all"
LIFT = f"{DATA}/lift544/trivial"
CSN = f"{T}/exp_2026-12-08_baseline_cs/art/code/tests/test_files/out/trivial_solutions/punch_2026-12-08/all"
CASES = "amba colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated".split()
NOINI_T = {json.loads(l)["spec"].split("/all/", 1)[1] for l in open(f"{T}/cmp_626_all/audit/ini_check.jsonl")
           if json.loads(l)["fail"] and json.loads(l)["group"] == "trivial"}
MAC = re.compile(r"^/private/tmp/.*?/scratchpad/")


def lab(p):
    if "lift544/" in p:
        p = re.sub(r"^/private/tmp/.*?/scratchpad/lift544/", f"{DATA}/lift544/", p)
        return re.sub(rf"^{DATA}/lift544/bw/r(\d)/", rf"{T}/exp_2026-12-02_buckworth_lift_r\1/", p)
    return MAC.sub(f"{RQ2L}/", p)


cpw = runpy.run_path(os.path.join(os.getcwd(), "scripts", "compare_prior_work.py"), run_name="cpw")
argv = sys.argv
sys.argv = [argv[0]]


def forms(spec, kind):
    df = spec._formulas_df
    rows = df[df["type"] == kind]
    # names normalised to alphanumerics and single underscores: the parser keeps ColorSort's "... level (2)" from the
    # original file, while the files it writes carry "..._level_2_"
    return [(re.sub(r"[^A-Za-z0-9]+", "_", n).strip("_"), f.to_str(formatter=f.spot_formatter))
            for n, f in zip(rows["name"], rows["formula"])]


def owner(n, names):
    c = [g for g in names if n == g or re.fullmatch(re.escape(g) + r"(_\d+)+", n)]
    return max(c, key=len) if c else None


def initial(f):
    return not re.match(r"^\s*(G|F|GF)\s*\(", f)


cache = {}


def load(p, theirs=False):
    if (p, theirs) not in cache:
        cache[(p, theirs)] = cpw["from_their_file"](p) if theirs else SpectraSpecification.from_file(p)
    return cache[(p, theirs)]


phi = json.load(open(f"{RQ2L}/phi_l.json"))
phi = {k: v for k, v in phi.items() if not k.startswith(("lift|", "genbuf|"))}
for k, v in json.load(open(f"{P}/lift544/phi_l.json")).items():
    phi[k] = [{"rep": lab(c["rep"])} for c in v]
for k, v in json.load(open(f"{G}/phi_genbuf.json")).items():
    phi[k] = v
rq2 = {}
for path in (f"{RQ2L}/buckworth_phi.jsonl", f"{P}/lift544/buckworth_phi.jsonl", f"{G}/rq2_genbuf.jsonl",
             f"{G}/rq2_roots_amba.jsonl", f"{G}/rq2_roots_amba_symfb.jsonl", f"{G}/rq2_roots_colorsort.jsonl",
             f"{T}/rq2_amba_rerun_2026-12-10/rq2_amba_rerun.jsonl"):
    for line in open(path) if os.path.exists(path) else []:
        r = json.loads(line)
        if r["key"].startswith("genbuf|") and path != f"{G}/rq2_genbuf.jsonl":
            continue
        r["_src"] = os.path.relpath(path, T)
        rq2[r["key"]] = r

cols = ["case", "trace", "learner", "triv_n", "triv_a_min", "triv_a_max", "triv_g_min", "triv_g_max", "triv_initial_removed",
        "ours_n", "ours_a_min", "ours_a_max", "ours_a_removed_max", "ours_forms_min", "ours_forms_max", "ours_g_changed_max",
        "theirs_n", "theirs_a_min", "theirs_a_max", "theirs_g_min", "theirs_g_max", "theirs_extra_names", "method", "source"]
out = []
for case in CASES:
    orig = load(f"{CS3L if case == 'lift' else CS3}/{case}/original.spectra")
    A, Gs = dict(forms(orig, FT.ASM)), dict(forms(orig, FT.GAR))
    for t in range(5):
        if case == "genbuf":
            tf = []
        else:
            d = f"{CSN}/colorsort_trace{t}" if case == "colorsort" and t != 2 else \
                f"{LIFT}/lift_trace{t}" if case == "lift" else f"{R9}/{case}_trace{t}"
            tf = [f for f in sorted(glob.glob(f"{d}/spec_*.spectra")) if f.split("/all/", 1)[-1] not in NOINI_T]
        ta, tg, tini = [], [], False
        for f in tf:
            s = load(f)
            ra = set(A) - {owner(n, A) for n, _ in forms(s, FT.ASM)}
            rg = set(Gs) - {owner(n, Gs) for n, _ in forms(s, FT.GAR)}
            ta.append(len(ra)); tg.append(len(rg))
            tini |= any(initial(A[n]) for n in ra) or any(initial(Gs[n]) for n in rg)
        for L in ("fastlas", "ilasp"):
            key = f"{case}|{t}|{L}"
            row = dict(case=case, trace=t, learner=L, triv_n=len(tf),
                       triv_a_min=min(ta, default="--"), triv_a_max=max(ta, default="--"),
                       triv_g_min=min(tg, default="--"), triv_g_max=max(tg, default="--"),
                       triv_initial_removed=("yes" if tini else "no") if tf else "--")
            reps = [c["rep"] for c in phi.get(key, [])]
            oa, orm, of, og = [], [], [], []
            for p in reps:
                s = load(p)
                byA, byG = collections.defaultdict(list), collections.defaultdict(list)
                for n, f in forms(s, FT.ASM):
                    o = owner(n, A)
                    if o: byA[o].append(f)
                for n, f in forms(s, FT.GAR):
                    o = owner(n, Gs)
                    if o: byG[o].append(f)
                deg = [a for a, fs in byA.items() if any(f != A[a] for f in fs) and A[a] not in fs]
                oa.append(len(deg)); orm.append(len(set(A) - set(byA)))
                of.append(sum(len(byA[a]) for a in deg))
                og.append(len(set(Gs) - set(byG)) + sum(1 for g, fs in byG.items() if any(f != Gs[g] for f in fs) and Gs[g] not in fs))
            row.update(ours_n=len(reps), ours_a_min=min(oa, default="--"), ours_a_max=max(oa, default="--"),
                       ours_a_removed_max=max(orm, default="--"), ours_forms_min=min(of, default="--"),
                       ours_forms_max=max(of, default="--"), ours_g_changed_max=max(og, default="--"))
            r = rq2.get(key)
            sols = [lab(x["answer"]) for x in (r or {}).get("phi", []) if x.get("solution")]
            xa, xg, extra = [], [], set()
            for p in sols:
                s = load(p, theirs=True)
                for O, kind, acc in ((A, FT.ASM, xa), (Gs, FT.GAR, xg)):
                    th = dict(forms(s, kind))
                    extra |= set(th) - set(O)
                    acc.append(sum(1 for n in O if n not in th or not are_equivalent(O[n], th[n])))
            row.update(theirs_n=len(sols), theirs_a_min=min(xa, default="--"), theirs_a_max=max(xa, default="--"),
                       theirs_g_min=min(xg, default="--"), theirs_g_max=max(xg, default="--"),
                       theirs_extra_names=",".join(sorted(extra)),
                       method="trivial: names; ours: Spot-form text, strict; theirs: per-name are_equivalent (truncated)",
                       source=(r or {}).get("_src", "") + f"; phi_l reps {len(reps)}")
            out.append(row)
            print(case, t, L, row["triv_a_max"], row["ours_a_max"], row["theirs_n"], flush=True)
with open(argv[1], "w") as fh:
    fh.write("\t".join(cols) + "\n")
    for r in out:
        fh.write("\t".join(str(r[c]) for c in cols) + "\n")
