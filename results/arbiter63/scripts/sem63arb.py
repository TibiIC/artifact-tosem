"""
Arbiter wave B: |Phi_l| up to semantic equivalence, exactly sem63v2.py's one() (thesis session, 11 Dec), with only the
run lookup adapted to wave B's one-directory layout: runs626.ftm_result_path(k, id) is pointed at a small JSON per run
written here from the lane logs (fx_post_arb3.sh post3_*.log, fx_post_arb3i.sh post3i_*.log: "final step rc=N"), with
dir = fixed/out/run<k>_<id>. Arbiter has no initial formula, so sem63v2's non-initial filter removes nothing.
    python3 sem63arb.py <id = trivial_arbiter_<t>_<learner>> <outdir>    (cwd: fixed/art/code at c80ad7f, env sourced)
"""
import glob, json, os, re, sys
F = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter/fixed"
rid, outdir = sys.argv[1], sys.argv[2]
J = f"{outdir}/ftm_json"
rc = {}
for p in sorted(glob.glob(f"{F}/post3_*.log") + glob.glob(f"{F}/post3i_*.log")):
    for line in open(p):
        m = re.search(r" (run(\d)_(trivial_arbiter_\d_\w+)): final step rc=(\d+)", line)
        if m:
            rc[(int(m[2]), m[3])] = int(m[4])
for k in range(1, 6):
    os.makedirs(f"{J}/{k}", exist_ok=True)
    if (k, rid) in rc:
        d = f"{F}/out/run{k}_{rid}"
        json.dump({"rc": rc[(k, rid)], "dir": d, "preferred": len(glob.glob(f"{d}/preferred_specs/*.spectra")),
                   "learned": len(glob.glob(f"{d}/final_specs/*.spectra")), "merge_line": ""}, open(f"{J}/{k}/{rid}.json", "w"))
sys.path.insert(0, "/vol/bitbucket/tg4018/cmp_626_all"); sys.path.insert(0, os.getcwd())
import runs626
runs626.ftm_result_path = lambda k, i: f"{J}/{k}/{i}.json"
sys.path.insert(0, "/vol/bitbucket/tg4018/sem63_2026-12-10")
import sem63v2
sem63v2.one(rid, outdir)
