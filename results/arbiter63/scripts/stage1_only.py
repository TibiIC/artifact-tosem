#!/usr/bin/env python3
"""
Arbiter 6.3 FastLAS, Table 4 Preferred count (thesis session 12 Dec; post-processing of finished searches, not a rerun):
filter_then_merge.py's stages 0, 0a and 1 only, with its own load_solution/write_all and the artifact's filter_preferred
(art/code c80ad7f), written to a mirror dir instead of <run_dir>/preferred_specs so it cannot collide with the post3
lanes when they reach these searches. No merge.
    python stage1_only.py <run_dir> <out_dir>
"""
import glob, importlib.util, os, sys
CODE = "/vol/bitbucket/tg4018/exp_2026-12-09_arbiter/fixed/art/code"
sys.path.insert(0, CODE)
spec_ = importlib.util.spec_from_file_location("ftm", os.path.join(CODE, "scripts", "filter_then_merge.py"))
ftm = importlib.util.module_from_spec(spec_); spec_.loader.exec_module(ftm)
from spec_repair.ltl_types import GR1FormulaType  # noqa: E402
run_dir, out = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(os.path.join(run_dir, "final_specs", "*.spectra")))
print(f"stage 0  final specs on disk          {len(files)}", flush=True)
if not files:
    sys.exit(1)
specs = [s for s in map(ftm.load_solution, files) if s is not None]
if len(specs) < len(files):
    print(f"stage 0  valid final specs            {len(specs)}", flush=True)
if not specs:
    sys.exit(1)
by_text = {}
for s in specs:
    by_text.setdefault(s.to_str(), s)
if len(by_text) < len(specs):
    print(f"stage 0a identical serialisations     {len(specs)} -> {len(by_text)}", flush=True)
    specs = list(by_text.values())
preferred = ftm.filter_preferred(specs)
df = preferred[0]._formulas_df
n_asm = int((df["type"] == GR1FormulaType.ASM).sum())
print(f"stage 1  filterPreferred              {len(preferred)}   (|A*| = {n_asm} assumptions)", flush=True)
ftm.write_all(out, preferred)
print(f"         written to {out}", flush=True)
