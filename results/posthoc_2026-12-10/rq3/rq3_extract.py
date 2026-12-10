"""
Extract for the artifact (thesis session 10 Dec): everything rq3_60.py reads, so that the 6.2 RQ3 memory/time-share
numbers can be recomputed without the run logs. One gzip TSV, columns case, trace, learner, run, rc, search_secs, line:
  run 0, line "SEARCH time_median=<x> status=<s>"  one per search, from searches.csv (decides in_published_rule);
  run k, line "RUN"                                 one per run with a searches.tsv row and a log (rc, search_secs set);
  run k, line "<verbatim PERFMEM / PERFSUM line>"   every log line containing "PERFMEM " or "PERFSUM kind=", in order.
Absolute paths and hostnames would be replaced by <path> / <host>; none occur in these lines (checked, printed).
    python3 rq3_extract.py <out.tsv.gz>        (run where the logs are; imports rq3_60.py's helpers by copy)
"""
import csv, gzip, os, re, sys
T = "/vol/bitbucket/tg4018"
E = f"{T}/exp_2026-12-09_arbiter"
CASES = "amba colorsort elevator genbuf gyro lift minepump minepump_liveness pcar traffic_single traffic_updated".split()
L = ("fastlas", "ilasp")


def exp(case):
    return "r11" if case in ("colorsort", "genbuf") else "r12"


def run_dirs_exp(case):
    if case == "arbiter":
        return [f"{E}/main_r{k}" for k in range(1, 6)]
    if case == "lift":
        return [f"{T}/exp_2026-12-02_lift_r{k}" for k in range(1, 6)]
    e = exp(case)
    return [f"{T}/exp_2026-12-01_{e}"] + [f"{T}/exp_2026-12-01_{e}_rep{k}" for k in range(1, 5)]


def searches_tsv(d):
    rows = {}
    for line in open(f"{d}/searches.tsv") if os.path.exists(f"{d}/searches.tsv") else []:
        f = line.rstrip("\n").split("\t")
        rows[(f[0], f[1], int(f[2]))] = dict(secs=f[5], rc=f[6])
    return rows


S = {(r["case"], int(r["trace"]), r["learner"]): r for r in csv.DictReader(open(f"{T}/paper_rows_2026-12-04/out/searches.csv"))}
S.update({(r["case"], int(r["trace"]), r["learner"]): r for r in csv.DictReader(open(f"{E}/rows62/out/searches.csv"))})
PATH, HOST = re.compile(r"/(vol|homes|tmp|private|Users|home)/\S*"), re.compile(r"\b(gpu\d+|hopper|cloud-vm-[\w-]+)\b")
n = {"runs": 0, "lines": 0, "scrubbed": 0}
with gzip.open(sys.argv[1], "wt") as out:
    out.write("case\ttrace\tlearner\trun\trc\tsearch_secs\tline\n")
    for c in CASES + ["arbiter"]:
        tsvs = [searches_tsv(d) for d in run_dirs_exp(c)]
        for t in range(5):
            for l in L:
                s = S[(c, t, l)]
                out.write(f"{c}\t{t}\t{l}\t0\t\t\tSEARCH time_median={s['time_median']} status={s['status']}\n")
                for k, (d, tv) in enumerate(zip(run_dirs_exp(c), tsvs), 1):
                    p, run = f"{d}/logs/{c}_{t}_{l}.log", tv.get((l, c, t))
                    if not run or not os.path.exists(p):
                        continue
                    n["runs"] += 1
                    out.write(f"{c}\t{t}\t{l}\t{k}\t{run['rc']}\t{run['secs']}\tRUN\n")
                    for line in open(p, errors="replace"):
                        if "PERFMEM " in line or "PERFSUM kind=" in line:
                            x = HOST.sub("<host>", PATH.sub("<path>", line.rstrip("\n")))
                            n["scrubbed"] += x != line.rstrip("\n")
                            out.write(f"{c}\t{t}\t{l}\t{k}\t{run['rc']}\t{run['secs']}\t{x}\n")
                            n["lines"] += 1
print(n)
