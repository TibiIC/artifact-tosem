"""
Truncated vs infinite-trace semantics over the journal's failures (thesis session 11 Dec; read-only): step 2.
For every pair of tvi_collect.py's pairs.jsonl in the chosen rows, each needed relation under both semantics, by the
method of cls63inf.py / trunc63.py (audit translation trunc_spot, Spot 2.14.5 ltlfilt):
  trunc  /\\L <=^- /\\R  (trunc_spot.implication, the comparison semantics)
  inf    the same check with G(!"__e") added on the left (no end of trace: plain LTL on infinite words)
Relation per type as compare_reduced.relation; preference as each RQ: mode "full" = compare_reduced.preference(asm, gar)
(6.2 RQ2), mode "gar" = the guarantee relation alone (6.3, paper_inputs GPREF). Class = rq2_lab/classify.py.
Sanity: the trunc relation of every pair must equal the journal's recorded one (asm and gar for "full", gar for "gar").
For every direction that fails under trunc and holds under inf, the witness word of (LEFT & !RIGHT) from
`ltl2tgba --stats=%w` on the trunc side, and its length (positions before the first state with __e).
Their answers are read as compare_prior_work.from_their_file does (expand_response_patterns, from the code's own source).
Implications are decided once per distinct (left set, right set, semantics); results cached in <W>/impl_cache_<rows>.jsonl.
    python3 tvi.py <W> <procs> <row>...        (rows: 62rq2 63rq2 63rq1 ...)
"""
import ast, collections, json, multiprocessing as mp, os, re, subprocess, sys, tempfile, time
sys.path.insert(0, "/vol/bitbucket/tg4018/cmp_626_all/audit"); sys.path.insert(0, "/vol/bitbucket/tg4018/rq2_lab")
from trunc_eval import parse_spec  # noqa: E402
from trunc_spot import implication, LTLFILT  # noqa: E402
from classify import classify  # noqa: E402
LTL2TGBA = LTLFILT.replace("ltlfilt", "ltl2tgba")
W, PROCS, ROWS = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
PWC = "/vol/bitbucket/tg4018/cmp_2026-12-02/code/spec_repair/diagnosis/prior_work_comparison.py"
_src = open(PWC).read()
_ns = {}
for node in ast.parse(_src).body:   # RESPONSE_PATTERN and expand_response_patterns, verbatim from the code
    if (isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "RESPONSE_PATTERN" for t in node.targets)) or \
            (isinstance(node, ast.FunctionDef) and node.name == "expand_response_patterns"):
        exec(compile(ast.Module([node], []), PWC, "exec"), _ns)
expand = _ns["expand_response_patterns"]


def load(path, theirs):
    if theirs:
        with tempfile.NamedTemporaryFile("w", suffix=".spectra", delete=False) as f:
            f.write(expand(open(path).read()))
        try:
            fs = parse_spec(f.name)
        finally:
            os.unlink(f.name)
    else:
        fs = parse_spec(path)
    return {"asm": tuple(sorted(f for k, n, f in fs if k == "asm")), "gar": tuple(sorted(f for k, n, f in fs if k == "gar"))}


def relation(ab, ba):
    return {(True, True): "=", (True, False): "<", (False, True): ">", (False, False): "||"}[(ab, ba)]


def preference(ra, rg):            # compare_reduced.preference
    if ra == "=" and rg == "=":
        return "equiv"
    if ra in ("<", "=") and rg in ("<", "="):
        return "left"
    if ra in (">", "=") and rg in (">", "="):
        return "right"
    return "incomparable"


GPREF = {"<": "left", "=": "equiv", ">": "right", "||": "incomparable"}


def formulas(L, R, sem):
    Ls, Rs = implication(list(L), list(R))
    if sem == "inf":
        Ls = f'{Ls} & G(!"__e")'
    return Ls, Rs


def decide(job):
    L, R, sem = job
    Ls, Rs = formulas(L, R, sem)
    t0 = time.time()
    p = subprocess.run([LTLFILT, "-c", "-f", Ls, f"--imply={Rs}"], capture_output=True, text=True)
    out = p.stdout.strip()
    if out not in ("0", "1"):
        return job, {"error": f"ltlfilt exit {p.returncode}: {p.stderr.strip()[:300]}"}
    return job, {"holds": out == "1", "s": round(time.time() - t0, 1)}


def witness(job):
    L, R, sem = job
    Ls, Rs = formulas(L, R, sem)
    p = subprocess.run([LTL2TGBA, "-f", f"({Ls}) & !({Rs})", "--stats=%w"], capture_output=True, text=True)
    return job, p.stdout.strip() or f"ERROR {p.stderr.strip()[:300]}"


def wlen(w):
    """positions before the first state that sets __e (the finite trace's length), and the word without the Y atoms"""
    m = re.match(r"^(.*?)(?:cycle\{(.*)\})?$", w.strip())
    prefix = [s.strip() for s in m.group(1).split(";") if s.strip()] if m.group(1) else []
    cyc = [s.strip() for s in m.group(2).split(";")] if m.group(2) else []
    def has_e(s):
        return any(lit.strip() in ("__e", '"__e"') for lit in s.split("&"))
    clean = lambda s: " & ".join(l.strip() for l in s.split("&") if "__y" not in l) or "1"
    word = [clean(s) for s in prefix] + ([f"cycle{{{'; '.join(clean(s) for s in cyc)}}}"] if cyc else [])
    for i, s in enumerate(prefix):
        if has_e(s):
            return i, word
    if cyc and has_e(cyc[0]):
        return len(prefix), word
    return None, word


key = lambda job: json.dumps(job)
CACHE = f"{W}/impl_cache_{'_'.join(ROWS)}.jsonl"
cache = {}
for l in open(CACHE) if os.path.exists(CACHE) else []:
    r = json.loads(l)
    cache[r["k"]] = r["v"]
EXCL = set(filter(None, os.environ.get("TVI_EXCLUDE", "").split(",")))   # units left out of a partial report
pairs = [p for p in map(json.loads, open(f"{W}/pairs.jsonl")) if p["row"] in ROWS and p["unit"] not in EXCL]
units = [u for u in json.load(open(f"{W}/units.json")) if u["row"] in ROWS and u["unit"] not in EXCL]
spec = {}
for p in pairs:
    for path, th in ((p["ours"], False), (p["base"], p["base_theirs"])):
        if (path, th) not in spec:
            spec[(path, th)] = load(path, th)
kinds = lambda p: ("asm", "gar") if p["mode"] == "full" else ("gar",)
jobs = set()
for p in pairs:
    o, b = spec[(p["ours"], False)], spec[(p["base"], p["base_theirs"])]
    for kd in kinds(p):
        for sem in ("trunc", "inf"):
            jobs.add((o[kd], b[kd], sem)); jobs.add((b[kd], o[kd], sem))
todo = [j for j in jobs if key(j) not in cache]
print(f"rows {ROWS}: {len(units)} units, {len(pairs)} pairs, {len(jobs)} distinct implications, {len(todo)} to decide", flush=True)
t0 = time.time()
with mp.get_context("fork").Pool(PROCS) as pool, open(CACHE, "a") as cf:
    for i, (job, v) in enumerate(pool.imap_unordered(decide, sorted(todo, key=lambda j: len(key(j))), chunksize=1), 1):
        cache[key(job)] = v
        cf.write(json.dumps({"k": key(job), "v": v}) + "\n"); cf.flush()
        if i % 50 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)} decided after {time.time() - t0:.0f}s", flush=True)
errors = [k for k in map(key, jobs) if "error" in cache[k]]
if errors:
    print("ERRORS", len(errors), cache[errors[0]], flush=True)
H = lambda L, R, sem: cache[key((L, R, sem))].get("holds")
# flips need witnesses: a direction that fails under trunc and holds under inf
wjobs = set()
res_pairs = []
for p in pairs:
    o, b = spec[(p["ours"], False)], spec[(p["base"], p["base_theirs"])]
    r = {"ours": p["ours"], "base": p["base"]}
    for sem in ("trunc", "inf"):
        rel = {kd: relation(H(o[kd], b[kd], sem), H(b[kd], o[kd], sem)) for kd in kinds(p)}
        r[sem] = dict(rel, pref=preference(rel["asm"], rel["gar"]) if p["mode"] == "full" else GPREF[rel["gar"]])
    r["journal"] = {"asm": p["j_asm"], "gar": p["j_gar"], "pref": p["j_pref"]}
    r["sanity_ok"] = all(r["trunc"][kd] == p[f"j_{kd}"] for kd in kinds(p)) and r["trunc"]["pref"] == p["j_pref"]
    r["dirs_flipped"] = []
    for kd in kinds(p):
        for d, (L, R) in (("ours=>base", (o[kd], b[kd])), ("base=>ours", (b[kd], o[kd]))):
            if H(L, R, "trunc") is False and H(L, R, "inf") is True:
                r["dirs_flipped"].append({"type": kd, "direction": d, "job": key((L, R, "trunc"))})
                wjobs.add((L, R, "trunc"))
    res_pairs.append((p, r))
wit = {}
if wjobs:
    print(f"witnesses for {len(wjobs)} flipped directions", flush=True)
    for job in wjobs:      # tvi_inc.py's incremental decisions carry their own witness of LEFT & !RIGHT
        if cache[key(job)].get("witness"):
            wit[key(job)] = cache[key(job)]["witness"]
    with mp.get_context("fork").Pool(PROCS) as pool:
        for job, w in pool.imap_unordered(witness, sorted((j for j in wjobs if key(j) not in wit), key=lambda j: len(key(j)))):
            wit[key(job)] = w
for p, r in res_pairs:
    for f in r["dirs_flipped"]:
        w = wit[f.pop("job")]
        n, word = wlen(w) if not w.startswith("ERROR") else (None, [])
        f.update(witness=w, witness_without_Y=word, length=n)
by_unit = collections.defaultdict(list)
for p, r in res_pairs:
    by_unit[p["unit"]].append(r)
out = {"rows": ROWS, "units": []}
for u in units:
    rs = by_unit.get(u["unit"], [])
    rec = {k: u[k] for k in ("row", "unit", "mode", "journal_class") if k in u}
    rec["recomputed_class_from_journal_verdicts"] = u.get("recomputed_class")
    rec["pairs"] = len(rs)
    if rs:
        for sem in ("trunc", "inf"):
            rel = {(r["ours"], r["base"]): r[sem]["pref"] for r in rs}
            rec[f"{sem}_class"] = classify(sorted({r["ours"] for r in rs}), sorted({r["base"] for r in rs}), rel)
        rec["sanity_mismatches"] = sum(not r["sanity_ok"] for r in rs)
        rec["verdicts_changed"] = sum(r["trunc"]["pref"] != r["inf"]["pref"] for r in rs)
        rec["relations_changed"] = sum(r["trunc"] != r["inf"] for r in rs)
        rec["changes"] = dict(collections.Counter(f"{r['trunc']['pref']} -> {r['inf']['pref']}" for r in rs
                                                  if r["trunc"]["pref"] != r["inf"]["pref"]))
        rec["flipped_pairs"] = [r for r in rs if r["trunc"] != r["inf"]]
        rec["max_witness_length"] = max((f["length"] for r in rs for f in r["dirs_flipped"] if f["length"] is not None), default=None)
    out["units"].append(rec)
    print(rec["unit"], rec["journal_class"], "trunc:", rec.get("trunc_class"), "inf:", rec.get("inf_class"),
          "pairs", rec["pairs"], "sanity_mismatch", rec.get("sanity_mismatches"), "pref_changed", rec.get("verdicts_changed"),
          rec.get("changes"), "rel_changed", rec.get("relations_changed"), flush=True)
tag = "_".join(ROWS) + ("_partial" if EXCL else "")
json.dump(out, open(f"{W}/tvi_{tag}.json", "w"), indent=1)
with open(f"{W}/tvi_{tag}.tsv", "w") as f:
    f.write("row\tunit\tmode\tjournal_class\ttrunc_class\tinf_class\tpairs\tsanity_mismatches\tverdicts_changed\t"
            "relations_changed\tchanges\tflipped_directions\twitness_lengths\n")
    for u in out["units"]:
        fl = [x for r in u.get("flipped_pairs", []) for x in r["dirs_flipped"]]
        f.write("\t".join(str(x) for x in (u["row"], u["unit"], u["mode"], u["journal_class"], u.get("trunc_class", ""),
                                            u.get("inf_class", ""), u["pairs"], u.get("sanity_mismatches", ""),
                                            u.get("verdicts_changed", ""), u.get("relations_changed", ""),
                                            json.dumps(u.get("changes", {})), len(fl),
                                            ",".join(str(x["length"]) for x in fl))) + "\n")
print("written", f"{W}/tvi_{tag}.json", flush=True)
