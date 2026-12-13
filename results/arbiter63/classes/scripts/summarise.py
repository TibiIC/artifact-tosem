"""Per-search class table from the test logs: python summarise.py <logs dir> > classes.tsv"""
import glob, json, re, sys
L = sys.argv[1]
S, C, E = {}, {}, {}
for f in sorted(glob.glob(f"{L}/*.log")):
    for line in open(f, errors="replace"):
        if line.startswith("DECIDE_S "): d = json.loads(line[9:]); S[d["id"]] = d
        elif line.startswith("DECIDE "): d = json.loads(line[7:]); C[d["id"]] = d
        elif line.startswith("VERDICT "): d = json.loads(line[8:]); E[d["id"]] = d
cols = ["id", "run", "trace", "class", "earlyS_spec0_witness", "a_R_size", "a_R_realisable", "a_R_vs_spec1",
        "i_spec1_failing_g", "ii_spec0_W", "ii_spec0_W_realisable", "ii_spec0_W_is_MSS", "ii_spec0_first_h",
        "ii_spec1_W", "ii_spec1_W_realisable", "ii_spec1_W_is_MSS", "ii_spec1_first_h"]
print("\t".join(cols))
for i in sorted(set(S) | set(C) | set(E), key=lambda x: (int(x[3]), int(re.findall(r"arbiter_(\d)", x)[0]))):
    s, c, e = S.get(i, {}), C.get(i, {}), E.get(i, {})
    x0, x1 = c.get("x", {}).get("spec_0.spectra", {}), c.get("x", {}).get("spec_1.spectra", {})
    wit0 = e.get("witnesses", {}).get("spec_0.spectra") if e.get("witness_realisable", {}).get(e.get("witnesses", {}).get("spec_0.spectra")) else None
    exact = all(v.get("W_realisable") for v in (x0, x1))
    no_down = all(v.get("W_realisable") and not v.get("W_is_MSS") for v in (x0, x1))   # no MSS <= x: O excluded, no MSS equivalent to x
    if not (x0 and x1 and e):
        cls = "pending"
    elif wit0 and s.get("R_realisable") and s.get("R_vs_x_gar") in ("<", "=") and no_down:
        cls = "S"
    elif x1.get("i_first_failing_g") and x1.get("W_realisable") and not x1.get("W_is_MSS") and no_down:
        cls = "F"
    else:
        cls = "undecided"
    print("\t".join(str(v) for v in [i, i[3], re.findall(r"arbiter_(\d)", i)[0], cls, wit0, s.get("R_size"),
          s.get("R_realisable"), s.get("R_vs_x_gar"), x1.get("i_first_failing_g"), x0.get("W_size"),
          x0.get("W_realisable"), x0.get("W_is_MSS"), (x0.get("first_h_keeping_W_realisable") or {}).get("name"),
          x1.get("W_size"), x1.get("W_realisable"), x1.get("W_is_MSS"),
          (x1.get("first_h_keeping_W_realisable") or {}).get("name")]))
