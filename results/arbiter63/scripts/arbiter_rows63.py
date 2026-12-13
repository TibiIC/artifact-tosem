"""
Arbiter 6.3 rows (wave B, exp_2026-12-09_arbiter/fixed; thesis session 10 Dec), read-only, with the published 6.3
definitions applied to wave B's own one-directory layout (runs626/bench63 take only list entries):
  runs.tsv     per search x run: status (cap = rc 124; OOM = Slurm oom_kill in the search log; done = rc 0), seconds,
               final_specs, final step rc / preferred / merged (fx_post_arb3.sh, ILASP half fx_post_arb3i.sh), RQ1 class (compare_fixed e3dc1e59,
               guarantees, against the trivial solutions with the start's assumptions), left-out baselines.
  bench.tsv    per search (trace, learner): status counts, merged per run, |Phi_l| = distinct merged solutions over the
               five runs by the whitespace-normalised guarantee-formula set (bench63.py canon), classes per run.
  table13.tsv  table13.py: R / D / D_strict / changed / OUTSIDE over Phi_l (one representative per canon, first run first),
               against the start's intermediate.spectra (start assumptions, original guarantees); baseline changes =
               union over the trivial solutions of the trace of the guarantees they remove.
  garkeep.tsv  gar_keep63.py: every / none / some learned solution keeps every original guarantee (possibly degraded).
  degrades.tsv degrades63.py: min-max original guarantees removed by the trivial solutions (trivialGD only removes).
  check78_tasks.tsv  input for cmp_626_all/audit/check78.py (merge-fallback check 8, antichain check 7).
  table12.tsv  tab:searches_ga cells per (trace, learner): Found = valid final specs (cmp_626_all/valid_final_specs.py,
               run per search from the artifact code), Preferred, Merged as the median of the five runs; First = the
               median over the runs with a valid solution of rq3_gd_time.py's first_valid_s (seconds= of the first new
               step=gar SOLUTION line whose final spec the validity scan keeps), with min-max.
With <sem dir> (sem63arb.py outputs <id>.json), |Phi_l| is the semantic class count and Removes / Degrades / Outside are
taken over one representative per semantic class (as the published sem63 rows); without it, over the textual canon.
Arbiter has no initial formula, so no non-initial filter applies.
    python3 arbiter_rows63.py <out dir> [<sem dir>]     (cwd: fixed/art/code, search_env.sh sourced)
"""
import collections, csv, glob, json, os, re, statistics, subprocess, sys

OUT = sys.argv[1]
SEM = sys.argv[2] if len(sys.argv) > 2 else None
A = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter"
F = f"{A}/fixed"
TRIV = f"{A}/base/art/code/tests/test_files/out/trivial_solutions/punch_2026-12-10/all"
ORIG = f"{A}/inputs/arbiter/original.spectra"
GAR = re.compile(r"^\s*guarantee\s*--\s*(\S+)\s*\n(.*?);", re.M | re.S)
norm = lambda f: re.sub(r"\s+", "", f)
gars = lambda p: [(n, norm(f)) for n, f in GAR.findall(open(p).read())]
canon = lambda p: frozenset(f for _, f in gars(p))
os.makedirs(OUT, exist_ok=True)


def owner(n, G):
    c = [g for g in G if n == g or re.fullmatch(re.escape(g) + r"(_\d+)+", n)]
    return max(c, key=len) if c else None


def write(name, rows):
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(f"{OUT}/{name}", "w", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t"); w.writeheader(); w.writerows(rows)


res = {}
for line in open(f"{F}/results.tsv"):
    f = line.rstrip("\n").split("\t")
    res[(f[0], f[2], int(f[4]))] = f            # (runk, learner, trace)
post = {}
for p in sorted(glob.glob(f"{F}/post3_*.log") + glob.glob(f"{F}/post3i_*.log")):    # fx_post_arb3.sh / fx_post_arb3i.sh lanes
    for line in open(p):
        m = re.search(r" (run\d_trivial_arbiter_\d_\w+): final step rc=(\d+)", line)
        if m:
            post[m[1]] = int(m[2])

SOL = re.compile(r"^SOLUTION seq=\d+ id=(\d+) new=(\d) seconds=([\d.]+) .*?step=(\w+) sha256=(\w+)", re.M)


VCACHE = f"{A}/rows63/validity_cache.jsonl"     # the searches are finished, so their final_specs no longer change
VC = {json.loads(l)["dir"]: json.loads(l)["result"] for l in open(VCACHE)} if os.path.exists(VCACHE) else {}


def validity(d):
    if d in VC:
        return VC[d]
    p = subprocess.run([sys.executable, "/vol/bitbucket/tg4018/cmp_626_all/valid_final_specs.py", d], capture_output=True, text=True)
    line = [l for l in p.stdout.splitlines() if l.startswith("VALID_FINAL_SPECS ")]
    if not line:
        raise RuntimeError(f"validity scan failed for {d}: {p.stderr[-300:]}")
    VC[d] = json.loads(line[-1].split(" ", 1)[1])
    with open(VCACHE, "a") as f:
        f.write(json.dumps({"dir": d, "result": VC[d]}) + "\n")
    return VC[d]


med = lambda xs: statistics.median(xs) if xs else ""
runs, bench, t13, keep, tasks, t12 = [], [], [], [], [], []
for t in range(5):
    trivial = sorted(glob.glob(f"{TRIV}/arbiter_trace{t}/spec_*.spectra"))
    for L in ("fastlas", "ilasp"):
        reps, per_run, cls, status, inter = {}, [], [], collections.Counter(), None
        found_v, pref_v, firsts = [], [], []
        for k in range(1, 6):
            ID = f"run{k}_trivial_arbiter_{t}_{L}"
            d = f"{F}/out/{ID}"
            r = res.get((f"run{k}", L, t))
            log = f"{F}/logs/{ID}.log"
            oom = os.path.exists(log) and re.search(r"oom_kill|Out Of Memory", open(log, errors="replace").read())
            st = "" if r is None else "OOM" if oom else "done" if r[8] == "0" else "cap" if r[8] in ("124", "137") else f"rc={r[8]}"
            status[st] += 1
            ftm = post.get(ID)
            merged = sorted(glob.glob(f"{d}/preferred_merged_specs/*.spectra"))
            cl, left_out = "", ""
            if os.path.exists(f"{d}/compare.log"):
                last = open(f"{d}/compare.log").read().strip().splitlines()
                m = re.match(r"class \(guarantees\): (.+?);", last[-1]) if last else None
                cl = m[1] if m else "?"
                left_out = ",".join(os.path.basename(x.split(": ")[-1]) for x in last if "left out" in x)
            elif os.path.exists(f"{d}/post_ok" if L == "ilasp" else f"{d}/post_done") and not merged:
                cl = "--"
            cls.append(cl)
            v = validity(d) if os.path.isdir(f"{d}/final_specs") else {"valid": 0, "excluded": []}
            excl = {x["name"] for x in v.get("excluded", [])}
            sols = SOL.findall(open(log, errors="replace").read()) if os.path.exists(log) else []
            valid_s = [float(sec) for i, n, sec, step, h in sols if n == "1" and step == "gar" and f"spec_{i}.spectra" not in excl]
            first = round(min(valid_s), 1) if valid_s else ""
            found_v.append(v["valid"])
            if first != "":
                firsts.append(first)
            if ftm == 0:
                pref_v.append(len(glob.glob(f"{d}/preferred_specs/*.spectra")))
            if inter is None and os.path.exists(f"{d}/intermediate.spectra"):
                inter = f"{d}/intermediate.spectra"
            if ftm == 0:
                per_run.append(len(merged))
                for p in merged:
                    reps.setdefault(canon(p), p)
                    tasks.append(("6.3", f"trivial_arbiter_{t}_{L}|run{k}", ORIG, p, "1"))
            runs.append(dict(run=k, trace=t, learner=L, status=st, secs=r[7] if r else "", final_specs=len(glob.glob(f"{d}/final_specs/*.spectra")),
                             ftm_rc="" if ftm is None else ftm, preferred=len(glob.glob(f"{d}/preferred_specs/*.spectra")) if ftm is not None else "",
                             merged=len(merged) if ftm is not None else "", rq1_class=cl, left_out=left_out,
                             valid_found=v["valid"], excluded=",".join(sorted(excl)), first_valid_s=first))
        t12.append(dict(trace=t, learner=L, status=" ".join(f"{s}:{n}" for s, n in sorted(status.items())),
                        found_median=med(found_v), preferred_median=med(pref_v), merged_median=med(per_run),
                        first_median=med(firsts), first_min=min(firsts) if firsts else "", first_max=max(firsts) if firsts else "",
                        n_runs_with_first=len(firsts), found_per_run="/".join(map(str, found_v)),
                        preferred_per_run="/".join(map(str, pref_v)), merged_per_run="/".join(map(str, per_run))))
        sj = f"{SEM}/trivial_arbiter_{t}_{L}.json" if SEM else None
        phi_sem, phi_text = None, len(reps)
        if sj and os.path.exists(sj):
            sd = json.load(open(sj))
            phi_sem = sd["phi_l_semantic"]
            reps = {i: c["rep"] for i, c in enumerate(sd["phi_l_classes"])}
        bench.append(dict(trace=t, learner=L, phi_l_semantic="" if phi_sem is None else phi_sem, status=" ".join(f"{s}:{n}" for s, n in sorted(status.items())),
                          merged_per_run="/".join(map(str, per_run)), phi_l_textual=phi_text, classes="/".join(cls)))
        # (with SEM, reps = one representative per semantic class; otherwise one per textual canon)
        if not reps:
            t13.append(dict(trace=t, learner=L, n_phi_l=0)); keep.append(dict(trace=t, learner=L, n_phi_l=0, keep_all="--"))
            continue
        orig = dict(gars(inter)); G = set(orig)
        base = set()
        for s in trivial:
            base |= G - {owner(n, G) for n, _ in gars(s)}
        Rs, Ds, D2s, outside, outside2, with_orig, unmatched, nkeep, rsets = [], [], [], 0, 0, 0, set(), 0, collections.Counter()
        for c, p in reps.items():
            by = collections.defaultdict(list)
            for n, f in gars(p):
                g = owner(n, G)
                (unmatched.add(n) if g is None else by[g].append(f))
            removed = G - set(by)
            degraded = {g for g, fs in by.items() if any(f != orig[g] for f in fs)}
            strict = {g for g in degraded if orig[g] not in by[g]}
            with_orig += any(orig[g] in by[g] for g in degraded)
            Rs.append(len(removed)); Ds.append(len(degraded)); D2s.append(len(strict))
            outside += bool((removed | degraded) - base); outside2 += bool((removed | strict) - base)
            nkeep += not removed
            if removed:
                rsets[",".join(sorted(removed))] += 1
        ch = [a + b for a, b in zip(Rs, Ds)]; ch2 = [a + b for a, b in zip(Rs, D2s)]
        t13.append(dict(trace=t, learner=L, n_phi_l=len(reps), r_min=min(Rs), r_max=max(Rs), d_min=min(Ds), d_max=max(Ds),
                        changed_min=min(ch), changed_max=max(ch), outside=outside, with_original_solutions=with_orig,
                        d_strict_min=min(D2s), d_strict_max=max(D2s), changed_strict_min=min(ch2), changed_strict_max=max(ch2),
                        outside_strict=outside2, baseline_changed=",".join(sorted(base)), unmatched_names=",".join(sorted(unmatched)),
                        orig_name_check=f"{len(G)} names from {inter}"))
        keep.append(dict(trace=t, learner=L, n_phi_l=len(reps),
                         keep_all="every" if nkeep == len(reps) else "none" if nkeep == 0 else "some",
                         n_removing=len(reps) - nkeep, removed_sets=";".join(f"{s}x{n}" for s, n in sorted(rsets.items())),
                         new_names=",".join(sorted(unmatched))))

deg = []
G0 = {n for n, _ in gars(ORIG)}
for t in range(5):
    ks = [len(G0 - {owner(n, G0) for n, _ in gars(s)}) for s in sorted(glob.glob(f"{TRIV}/arbiter_trace{t}/spec_*.spectra"))]
    deg.append(dict(trace=t, min=min(ks), max=max(ks), total=len(G0), n_trivial=len(ks), removed_per_spec="/".join(map(str, ks))))

write("runs.tsv", runs); write("bench.tsv", bench); write("table13.tsv", t13); write("garkeep.tsv", keep)
write("degrades.tsv", deg); write("table12.tsv", t12)
with open(f"{OUT}/check78_tasks.tsv", "w") as f:
    f.writelines("\t".join(x) + "\n" for x in tasks)
for r in bench:
    print(r)
