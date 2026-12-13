import glob, os, re, sys
E = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter"
probe = sys.argv[1:]
def gars(p):
    t = open(p).read()
    return {re.sub(r"\s+", "", f) for _, f in re.findall(r"guarantee\s*--\s*(\S+)\s*\n\s*(.*?);", t, flags=re.S)}
for ID in ("run1_trivial_arbiter_0_fastlas", "run4_trivial_arbiter_0_fastlas"):
    found = sorted(glob.glob(f"{E}/fixed/out/{ID}/final_specs/*.spectra"))
    pref = f"{E}/rows63/pref_only/{ID}/preferred_specs" if ID.startswith("run4") else f"{E}/fixed/out/{ID}/preferred_specs"
    prefs = sorted(glob.glob(pref + "/*.spectra"))
    F = [gars(p) for p in found]; P = [gars(p) for p in prefs]
    print(ID, "found", len(found), "preferred", len(prefs))
    for f in probe:
        print(f"   {f}: in {sum(f in s for s in F)} found, {sum(f in s for s in P)} preferred")
