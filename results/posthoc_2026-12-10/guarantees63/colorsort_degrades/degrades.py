"""Degrades for 6.3 trivial-start targets, as tosem_626_all_rqs_2026-12-04/paper_inputs.py baseline_change: per guarantee
name of the original, removed = absent from the start (the trivial solution spec_0), degraded = present but not
are_equivalent (spec_repair.model.spectra_specification). Textual fallback if a file does not parse.
    python3 degrades.py <case> <start .spectra> ...   (run from the artifact's code/ directory)
"""
import os, re, sys
sys.path.insert(0, os.getcwd())
from spec_repair.model.spectra_specification import SpectraSpecification, are_equivalent  # noqa: E402
from spec_repair.ltl_types import GR1FormulaType  # noqa: E402
CASES = os.path.join(os.getcwd(), "input-files", "case-studies", "spectra", "case_study_3")


def gars(path):
    s = SpectraSpecification.from_file(path)
    df = s._formulas_df
    return {r["name"]: r["formula"].to_str(formatter=r["formula"].spot_formatter) for _, r in df[df["type"] == GR1FormulaType.GAR].iterrows()}


from spec_repair.diagnosis.preferred_merge import _pair  # noqa: E402
import tempfile
case = sys.argv[1]
original = SpectraSpecification.from_file(os.path.join(CASES, case, "original.spectra"))
g_orig = original.extract_sub_specification(lambda x: x["type"] == GR1FormulaType.GAR)
for p in sys.argv[2:]:
    # orig = the guarantees of the intermediate <A_fixed, G> that run_fixed_assumptions.py writes (as paper_inputs.py
    # reads the run's intermediate.spectra), so duplicate guarantee names are numbered as in the start file
    a_fixed = SpectraSpecification.from_file(p).extract_sub_specification(lambda x: x["type"] == GR1FormulaType.ASM)
    with tempfile.NamedTemporaryFile("w", suffix=".spectra", delete=False) as f:
        f.write(_pair(a_fixed, g_orig).to_str())
    orig = gars(f.name)
    os.unlink(f.name)
    base = gars(p)
    removed = [n for n in orig if n not in base]
    degraded = [n for n in orig if n in base and not are_equivalent(orig[n], base[n])]
    extra = [n for n in base if n not in orig]
    print(f"{p}: {len(removed)} removed, {len(degraded)} degraded, {len(extra)} other, of {len(orig)} guarantees; "
          f"removed={removed} degraded={degraded}")
