"""
Truncated vs infinite (thesis session 11 Dec; read-only): the implications tvi.py has not decided yet, decided by the
incremental scheme of the journal's root_comparison (compare_roots), on the audit translation and in both semantics.
Exact: /\\L => /\\R iff /\\L => r for every r in R, and for each r
  sub := the formulas of L sharing an atom with r; loop:
    ctx & sub => r valid (ltlfilt --imply)                      -> holds
    else w := ltl2tgba --stats=%w of (ctx & sub & !r), made concrete (unset atoms false; rechecked to satisfy
         ctx & sub & !r, else the plain check of /\\L => r)
         every formula of L outside sub accepts w (ltlfilt --accept-word) -> fails; w is a witness of LEFT & !RIGHT
         else the formulas that reject w join sub
ctx = dom & every Y definition (trunc_spot.implication's left context), plus G(!"__e") for inf. sub only grows, so at
worst it reaches L, the plain check. Results go to the row's impl_cache (as tvi.py's, with "method": "incremental" and
the witness), which tvi.py then reads; tvi.py uses a cached witness instead of rerunning ltl2tgba on the whole formula.
    python3 tvi_inc.py <W> <procs> <row>...                  decide the jobs missing from impl_cache_<rows>.jsonl
    python3 tvi_inc.py <W> <procs> --validate <N> <row>...   recompute N decided jobs (evenly spaced, largest 10% left out) and compare
"""
import json, multiprocessing as mp, os, re, subprocess, sys, time
ARGS = sys.argv[1:]
sys.argv = [sys.argv[0], ARGS[0], "1", "x"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tvi.py")).read().split("key = lambda job")[0])
from trunc_spot import Tr, _ast, E  # noqa: E402
W, PROCS = ARGS[0], int(ARGS[1])
VALIDATE = int(ARGS[3]) if ARGS[2] == "--validate" else 0
ROWS = ARGS[4:] if VALIDATE else ARGS[2:]
LTLFILT_ = LTLFILT
ATOM = re.compile(r'"([^"]+)"')


def ltlfilt(args, stdin=None):
    p = subprocess.run([LTLFILT_] + args, input=stdin, capture_output=True, text=True)
    if p.returncode not in (0, 1):
        raise RuntimeError(f"ltlfilt {args[:2]} exit {p.returncode}: {p.stderr.strip()[:300]}")
    return p.stdout


def valid(left, right):
    out = ltlfilt(["-c", "-f", left, f"--imply={right}"]).strip()
    if out not in ("0", "1"):
        raise RuntimeError(out)
    return out == "1"


def word(f):
    """an accepted word of f; ltl2tgba's default optimisation ran out of memory on some GenBuf pieces (std::bad_alloc),
    so on failure it is asked again with --low --any (any automaton, little post-processing: same language)"""
    err = []
    for opts in ([], ["--low", "--any"]):
        p = subprocess.run([LTL2TGBA] + opts + ["-f", f, "--stats=%w"], capture_output=True, text=True)
        if p.stdout.strip() and p.stdout.strip() != "cycle{}":
            return p.stdout.strip()
        err.append(f"{opts} exit {p.returncode}: {p.stderr.strip()[:200]!r}")
    raise RuntimeError(f"ltl2tgba gave no word: {err}; formula length {len(f)}")


def concrete(w, names):
    def fix(letter):
        lits = [l.strip() for l in letter.split("&") if l.strip() not in ("", "1")]
        seen = {ATOM.sub(r"\1", l).lstrip("!").strip('"') for l in lits}
        return " & ".join(lits + [f'!"{n}"' for n in names if n not in seen]) or "1"
    m = re.match(r"^(.*?)(?:cycle\{(.*)\})?$", w.strip())
    pre = [fix(s) for s in m.group(1).split(";") if s.strip()] if m.group(1) else []
    cyc = [fix(s) for s in m.group(2).split(";")] if m.group(2) else []
    return "; ".join(pre + [f"cycle{{{'; '.join(cyc)}}}"])


def accepting(formulas, w):
    """indices of the formulas that accept the (concrete) word"""
    out = ltlfilt(["-F", "-", f"--accept-word={w}", "--format=%L"], "\n".join(formulas) + "\n")
    return {int(x) - 1 for x in out.split()}


def names_of(formulas):
    return sorted({a for f in formulas for a in ATOM.findall(f)})


def decide_inc(job):
    L, R, sem = job
    t0 = time.time()
    tr = Tr()
    tL = [tr.t(_ast(f), True) for f in L]
    tR = [tr.t(_ast(f), True) for f in R]
    ctx = [f"(!{E} & G({E} -> X{E}))"] + tr.defs + (['G(!"__e")'] if sem == "inf" else [])
    names = names_of(ctx + tL + tR)
    steps = fallbacks = 0
    for r in tR:
        ra = set(names_of([r])) - {"__e"}
        sub = {i for i, f in enumerate(tL) if (set(names_of([f])) - {"__e"}) & ra and not set(names_of([f])) <= {"__e"}}
        while True:
            steps += 1
            left = " & ".join(ctx + [tL[i] for i in sorted(sub)])
            if valid(left, r):
                break
            w = concrete(word(f"({left}) & !({r})"), names)
            if 0 not in accepting([f"({left}) & !({r})"], w):           # the concrete word must still be a counterexample
                fallbacks += 1
                full = " & ".join(ctx + tL)
                if valid(full, r):
                    break
                return job, {"holds": False, "s": round(time.time() - t0, 1), "method": "incremental", "steps": steps,
                             "fallbacks": fallbacks, "witness": word(f"({full}) & !({r})")}
            rest = [i for i in range(len(tL)) if i not in sub]
            acc = accepting([tL[i] for i in rest], w) if rest else set()
            rej = [rest[j] for j in range(len(rest)) if j not in acc]
            if not rej:
                return job, {"holds": False, "s": round(time.time() - t0, 1), "method": "incremental", "steps": steps,
                             "fallbacks": fallbacks, "witness": w}
            sub |= set(rej)
    return job, {"holds": True, "s": round(time.time() - t0, 1), "method": "incremental", "steps": steps, "fallbacks": fallbacks}


key = lambda job: json.dumps(job)
tag = "_".join(ROWS)
CACHE = f"{W}/impl_cache_{tag}.jsonl"
cache = {}
for path in [CACHE] + ([f"{W}/impl_cache_63rq2_63rq1.jsonl", f"{W}/impl_cache_arb63i.jsonl"] if VALIDATE else []):
    for l in open(path) if os.path.exists(path) else []:
        r = json.loads(l)
        if "holds" in r["v"] and r["v"].get("method") != "incremental":
            cache[r["k"]] = r["v"]
if VALIDATE:
    ks = sorted(cache, key=len)[:int(len(cache) * 0.9)]     # evenly spaced over all but the largest 10%
    step = max(1, len(ks) // VALIDATE)
    todo = [tuple(tuple(x) if isinstance(x, list) else x for x in json.loads(k)) for k in ks[::step]][:VALIDATE]
    agree = disagree = 0
    with mp.get_context("fork").Pool(PROCS) as pool:
        for job, v in pool.imap_unordered(decide_inc, todo):
            ok = v["holds"] == cache[key(job)]["holds"]
            agree += ok; disagree += not ok
            if not ok:
                print("DISAGREE", key(job)[:300], v, cache[key(job)], flush=True)
    print(f"validate: {agree} agree, {disagree} disagree of {len(todo)} (cache sizes {len(cache)})", flush=True)
    sys.exit(0)
pairs = [p for p in map(json.loads, open(f"{W}/pairs.jsonl")) if p["row"] in ROWS]
spec = {}
for p in pairs:
    for path, th in ((p["ours"], False), (p["base"], p["base_theirs"])):
        if (path, th) not in spec:
            spec[(path, th)] = load(path, th)
jobs = set()
for p in pairs:
    o, b = spec[(p["ours"], False)], spec[(p["base"], p["base_theirs"])]
    for kd in (("asm", "gar") if p["mode"] == "full" else ("gar",)):
        for sem in ("trunc", "inf"):
            jobs.add((o[kd], b[kd], sem)); jobs.add((b[kd], o[kd], sem))
todo = sorted((j for j in jobs if key(j) not in cache), key=lambda j: len(key(j)))
print(f"{len(jobs)} jobs, {len(todo)} undecided; incremental", flush=True)
t0 = time.time()
with mp.get_context("fork").Pool(PROCS) as pool, open(CACHE, "a") as cf:
    for i, (job, v) in enumerate(pool.imap_unordered(decide_inc, todo), 1):
        cf.write(json.dumps({"k": key(job), "v": v}) + "\n"); cf.flush()
        print(f"  {i}/{len(todo)} {job[2]} |L|={len(job[0])} |R|={len(job[1])} holds={v['holds']} steps={v['steps']} "
              f"fallbacks={v['fallbacks']} {v['s']}s (total {time.time() - t0:.0f}s)", flush=True)
print("done", flush=True)
