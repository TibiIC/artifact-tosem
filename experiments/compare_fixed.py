#!/usr/bin/env python3
"""
Section 6.3 comparisons for one target: every learned solution (<dir>/preferred_merged_specs) against every
specification of the baseline the run started from, on guarantees only (the assumptions are fixed by
construction): the preference of learned l over baseline x is that of their guarantee sets, from
scripts/compare_roots.py's `gar` relation ("<" l strictly stronger: l preferred, "=" equivalent, ">" x
preferred, "||" incomparable). The class is that of Section 6.1.4 (tables/classify.py) on that preference.

    python experiments/compare_fixed.py <dir> [--theirs] <baseline .spectra> [...]

Trivial-start targets: the baseline is every trivial solution of the (case study, trace). Buckworth-start
targets (--theirs): give every distinct answer of Buckworth et al. over their five runs that is a solution of our
problem (Phi_b, as in RQ2), leaving out answers their tool wrote without finishing its own checks (QUICKSTART §5).
Only the baseline specifications with the same assumptions as the start (equivalent under truncated semantics,
compare_roots' `asm` relation "=") are compared: every learned solution keeps the start's assumptions, so the others
differ from it in more than the guarantees (Section 6.3). The trivial solutions of a trace always share their
assumptions; for --theirs, his answers from other runs may not, and are reported and left out. Writes
<dir>/compare.jsonl and prints the class. Every comparison runs to a verdict, with no time limit.
"""
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(HERE)
CODE = os.path.join(ART, "code")
sys.path.insert(0, os.path.join(ART, "tables"))
from classify import classify  # noqa: E402

GPREF = {"<": "left", "=": "equiv", ">": "right", "||": "incomparable"}


def main(argv):
    theirs = "--theirs" in argv
    args = [a for a in argv if a != "--theirs"]
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    d, baseline = os.path.abspath(args[0]), [os.path.abspath(p) for p in args[1:]]
    learned = sorted(glob.glob(f"{d}/preferred_merged_specs/*.spectra"))
    rel, out = {}, []
    for m in learned:
        for x in baseline:
            cmd = [sys.executable, "scripts/compare_roots.py", m, x] + (["--right-theirs"] if theirs else [])
            p = subprocess.run(cmd, capture_output=True, text=True, cwd=CODE)
            line = [l for l in p.stdout.splitlines() if l.startswith("RESULT ")]
            if not line:
                print(f"comparison failed: {m} vs {x}\n{p.stderr[-400:]}", file=sys.stderr)
                return 1
            r = json.loads(line[-1][7:])
            rel[(m, x)] = GPREF[r["gar"]]
            out.append({"learned": m, "baseline": x, "asm": r["asm"], "gar": r["gar"],
                        "preference_full_spec": r["preference"], "preference_guarantees": rel[(m, x)]})
            print(f"   {os.path.basename(m)} vs {os.path.basename(x)}: G {r['gar']} -> {rel[(m, x)]}", flush=True)
    # Same assumptions as the start: every learned solution has the start's assumptions, so the asm relation of any
    # learned solution to x is that of the start to x.
    asm = {x: {r["asm"] for r in out if r["baseline"] == x} for x in baseline}
    kept = [x for x in baseline if not learned or asm[x] == {"="}]
    for x in baseline:
        if x not in kept:
            print(f"   left out (assumptions differ from the start's, asm {'/'.join(sorted(asm[x]))}): {x}", flush=True)
    for r in out:
        r["same_assumptions"] = r["baseline"] in kept
    with open(f"{d}/compare.jsonl", "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    cls = classify(learned, kept, rel) or "--"
    new = sum(all(rel[(m, x)] == "incomparable" for x in kept) for m in learned)
    print(f"class (guarantees): {cls}; {len(learned)} learned solution(s), {len(kept)} baseline specification(s) with the "
          f"start's assumptions ({len(baseline) - len(kept)} left out); new (incomparable to every one): {new}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
