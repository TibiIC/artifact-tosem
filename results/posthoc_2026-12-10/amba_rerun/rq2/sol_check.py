"""Is Buckworth et al.'s answer realisable (Spectra) and does it admit the trace? One process per answer:
Spectra's CLI binds to the thread that first calls it.   python sol_check.py <wt_red> <final.spectra> <trace>"""
import json, runpy, sys
R, path, trace_path = sys.argv[1:4]
sys.path.insert(0, R)
sys.argv = [sys.argv[0]]
cpw = runpy.run_path(f"{R}/scripts/compare_prior_work.py", run_name="cpw")
from spec_repair.util.file_util import read_file_lines
b = cpw["from_their_file"](path)
print("SOLCHECK " + json.dumps({"realisable": bool(cpw["realisable"](b)), "admits_trace": bool(cpw["admits_trace"](b, read_file_lines(trace_path)))}), flush=True)
