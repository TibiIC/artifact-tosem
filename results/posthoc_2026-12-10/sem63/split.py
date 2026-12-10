"""The 55 6.3 search ids, largest Phi_l (bench63.json) first, dealt alternately into two lines (one per host)."""
import csv, json
ids = sorted({f"{r['kind']}_{r['case']}_{r['trace']}_{r['learner']}" for r in csv.DictReader(open("/vol/bitbucket/tg4018/cmp_626_all/fixed_runs_2026-12-09.csv"))})
b = json.load(open("/vol/bitbucket/tg4018/cmp_626_all/bench63.json"))
key = lambda i: "|".join([i.split("_", 1)[0]] + i.split("_", 1)[1].rsplit("_", 2))
ids.sort(key=lambda i: -b.get(key(i), {}).get("phi_l", 0))
print(" ".join(ids[0::2]))
print(" ".join(ids[1::2]))
