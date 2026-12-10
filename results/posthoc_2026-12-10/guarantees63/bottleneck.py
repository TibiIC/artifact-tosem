"""
Read-only (thesis session 10 Dec, Tibi's hypothesis: counter-strategy computation for large unrealisable GR(1)
specifications is the main bottleneck of the searches that did not finish). Per search that stopped at the hour, ran
out of memory or gave up, every run's log: the seconds of the calls that FINISHED, by PERF kind (a call's PERF line is
written when it returns):
  learning = ilasp + fastlas; realisability; counter_strategy; cores (unrealisable-core enumeration); clingo (violation
  checks, counter-trace filtering); other = every other PERF kind (ltl_*, synthesis, ...);
and the call that was running when the search stopped:
  - the learner, if an ILPTASK start has no end (its own epoch, so its duration is exact);
  - otherwise "unidentified", with the search phase (status.txt) and the last finished call, and its duration
    estimated as wall - (last PERF-reported progress), i.e. wall - finished calls - finished ILPTASKs (upper bound,
    includes Python/JVM overhead).
wall = the run's own record (searches.tsv / results.tsv field: seconds), exit code from the same row.
    python3 bottleneck.py <out.tsv>
"""
import collections, glob, os, re, sys, time
T = "/vol/bitbucket/tg4018"
PERF = re.compile(r"^PERF kind=(\S+) seconds=([0-9.]+) cached=(\S+) status=(\S+)")
ILP = re.compile(r"^ILPTASK (start|end) depth=\d+ kind=(\S+) epoch=([0-9.]+)(?: seconds=([0-9.]+))?")
CAT = {"ilasp": "learning", "fastlas": "learning", "realisability": "realisability", "counter_strategy": "counter_strategy",
       "cores": "cores", "clingo": "clingo"}


def started(status):
    m = re.search(r"^started\s*:\s*(\S+ \S+)", open(status).read(), re.M) if status and os.path.exists(status) else None
    return time.mktime(time.strptime(m[1], "%Y-%m-%d %H:%M:%S")) if m else None


def field(status, key):
    m = re.search(rf"^{key}\s*:\s*(.*)$", open(status).read(), re.M) if status and os.path.exists(status) else None
    return m[1].strip() if m else ""


def analyse(log, status, wall, rc):
    sec = collections.defaultdict(float)
    last = ""
    ilp_open, ilp_done = None, 0.0
    oom = heap = False
    for l in open(log, errors="replace"):
        m = PERF.match(l)
        if m:
            sec[CAT.get(m[1], "other")] += float(m[2])
            last = f"{m[1]} {float(m[2]):.1f}s {m[4]}"
            continue
        m = ILP.match(l)
        if m:
            if m[1] == "start":
                ilp_open = float(m[3])
            else:
                ilp_open = None
        if "Out Of Memory" in l or "oom_kill" in l:
            oom = True
        if "ran out of heap" in l or "OutOfMemoryError" in l:
            heap = True
    t0 = started(status)
    finished = sum(sec.values())
    if ilp_open is not None and t0:
        inflight, inflight_s = "learning (ILPTASK open)", wall - (ilp_open - t0)
    elif ilp_open is not None:
        inflight, inflight_s = "learning (ILPTASK open)", None
    else:
        inflight, inflight_s = f"unidentified, phase '{field(status, 'phase')}', after {last or 'no finished call'}", \
            max(wall - finished, 0.0)
    return dict(wall=wall, rc=rc, oom=oom, heap_exhausted=heap,
                **{k: round(sec[k], 1) for k in ("learning", "realisability", "counter_strategy", "cores", "clingo", "other")},
                inflight=inflight, inflight_s=round(inflight_s, 1) if inflight_s is not None else "",
                phase=field(status, "phase"), last_finished=last, log=log.replace(T + "/", ""))


rows = []
# 6.2: run 1 = R11 / Lift r1, then rep1-4 / Lift r2-5
for case, ts, L in (("colorsort", range(5), "ilasp"), ("genbuf", (0, 2, 3, 4), "ilasp"), ("lift", (4,), "ilasp")):
    dirs = [f"{T}/exp_2026-12-02_lift_r{k}" for k in range(1, 6)] if case == "lift" else \
        [f"{T}/exp_2026-12-01_r11"] + [f"{T}/exp_2026-12-01_r11_rep{k}" for k in range(1, 5)]
    date = "2026-12-02" if case == "lift" else "2026-12-01"
    for t in ts:
        for k, d in enumerate(dirs, 1):
            row = next((r for r in (l.rstrip("\n").split("\t") for l in open(f"{d}/searches.tsv"))
                        if r[0] == L and r[1] == case and r[2] == str(t)), None)
            log = f"{d}/logs/{case}_{t}_{L}.log"
            if not row or not os.path.exists(log):
                continue
            st = f"{d}/SpecRepair/tests/test_files/out/case_study_3/{case}_trace{t}_ogis_{date}/status.txt"
            rows.append(dict(section="6.2", case=case, trace=t, start="", learner=L, run=k,
                             **analyse(log, st, float(row[5]), int(row[6]))))
# 6.3
FIX = [f"{T}/exp_2026-12-02_fixed"] + [f"{T}/exp_2026-12-04_fixed_rep{k}" for k in range(2, 6)]
LIFT = [f"{T}/exp_2026-12-03_fixed_lift"] + [f"{T}/exp_2026-12-04_fixed_lift_rep{k}" for k in range(2, 6)]
for kind, case, t, L, dirs in [("trivial", "colorsort", 2, "fastlas", FIX), ("trivial", "colorsort", 2, "ilasp", FIX),
                               ("theirs", "genbuf", 2, "fastlas", FIX), ("trivial", "lift", 1, "ilasp", LIFT),
                               ("trivial", "lift", 4, "ilasp", LIFT)]:
    for k, d in enumerate(dirs, 1):
        rid = f"{kind}_{case}_{t}_{L}"
        row = next((r for r in (l.rstrip("\n").split("\t") for l in open(f"{d}/results.tsv"))
                    if r[:4] == [kind, L, case, str(t)]), None)
        log = f"{d}/logs/{rid}.log"
        if not row or not os.path.exists(log):
            continue
        rows.append(dict(section="6.3", case=case, trace=t, start=kind, learner=L, run=k,
                         **analyse(log, f"{d}/out/{rid}/status.txt", float(row[6]), int(row[7]))))
CS = f"{T}/exp_2026-12-08_fixed_cs"
for r in (l.rstrip("\n").split("\t") for l in open(f"{CS}/results.tsv")):
    run, kind, L, case, t = r[0], r[1], r[2], r[3], r[4]
    rid = f"{run}_{kind}_{case}_{t}_{L}"
    log = f"{CS}/logs/{rid}.log"
    if os.path.exists(log):
        rows.append(dict(section="6.3", case=case, trace=int(t), start=kind, learner=L, run=int(run[3:]),
                         **analyse(log, f"{CS}/out/{rid}/status.txt", float(r[7]), int(r[8]))))
rows.sort(key=lambda r: (r["section"], r["case"], r["trace"], r["learner"], r["run"]))
with open(sys.argv[1], "w") as fh:
    fh.write("\t".join(rows[0]) + "\n")
    for r in rows:
        fh.write("\t".join(str(v) for v in r.values()) + "\n")
print(len(rows), "runs")
