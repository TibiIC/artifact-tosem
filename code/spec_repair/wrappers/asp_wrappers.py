import os
import re
from typing import Optional

from spec_repair.config import FASTLAS, MAX_ASP_HYPOTHESES, PROJECT_PATH
from spec_repair.enums import ExpType
from spec_repair.exceptions import SolverInvocationError
from spec_repair.util.subprocess_util import run_subprocess, create_cmd
from spec_repair.util import perf
from spec_repair.util.asp_trace_util import run_clingo_raw
from spec_repair.util.file_util import discard_temp_file, generate_filename, generate_temp_filename, write_to_file, read_file_lines, \
    write_file


def integrate_pylasp(las_file):
    pylasp_script = generate_pylasp_script(las_file)
    pylasp_script = edit_pylasp_for_min_score(pylasp_script, MAX_ASP_HYPOTHESES)
    append_pylasp_script(las_file, pylasp_script)


def generate_pylasp_script(las_file):
    cmd = create_cmd(['ILASP', '--version=4', las_file, '-p'])
    pylasp_script = run_subprocess(cmd)
    if pylasp_script == "b''":
        raise ValueError("ILASP Error! No pylasp_script returned!")
    return pylasp_script


def edit_pylasp_for_min_score(output, n_solutions):
    output = re.sub(r"^b\"", "", output)
    output = re.sub("\"$", "", output)
    max_sol = r"\nmax_solutions = " + str(n_solutions) + "\n\n\\1"
    output = re.sub(r"(ilasp\.cdilp\.initialise\(\))", max_sol, output)
    output = re.sub(r"while c_egs and solve_result is not None:",
                    r"solution_count = 0\n\nwhile solution_count < max_solutions and solve_result is not None:\n  if c_egs:",
                    output)
    lines = output.split("\n")
    shift = False
    for i, line in enumerate(lines):
        if line == "  ce = ilasp.get_example(c_egs[0]['id'])":
            shift = True
        if shift:
            lines[i] = "  " + line
        if line == "    ilasp.cdilp.add_coverage_constraint(constraint, [ce['id']])":
            shift = False
    output = '\n'.join(lines)
    input_lines = read_file_lines(f"{PROJECT_PATH}/files/input_text_for_pylasp.txt")
    output = re.sub(r"(    c_egs = ilasp\.find_all_counterexamples\(solve_result\))",
                    r"\1\n" + ''.join(input_lines),
                    output)
    output = re.sub(r"if solve_result:\n  print\(ilasp.hypothesis_to_string\(solve_result\['hypothesis'\]\)\)\nelse:",
                    r"if solution_count == 0:",
                    output)
    return output

def edit_pylasp_for_max_score(output, n_solutions):
    output = re.sub(r"^b\"", "", output)
    output = re.sub("\"$", "", output)

    max_sol = r"\nmax_solutions = " + str(n_solutions) + "\n\n\\1"
    output = re.sub(r"(ilasp\.cdilp\.initialise\(\))", max_sol, output)

    output = re.sub(
        r"while c_egs and solve_result is not None:",
        r"all_solutions = []  # collect (score, hypothesis_string) for every solution found\n\nwhile solve_result is not None:\n  if c_egs:",
        output
    )

    lines = output.split("\n")
    shift = False
    for i, line in enumerate(lines):
        if line == "  ce = ilasp.get_example(c_egs[0]['id'])":
            shift = True
        if shift:
            lines[i] = "  " + line
        if line == "    ilasp.cdilp.add_coverage_constraint(constraint, [ce['id']])":
            shift = False

    output = "\n".join(lines)

    output = re.sub(
        r"(    c_egs = ilasp\.find_all_counterexamples\(solve_result\))\n",
        r"""\1
    if not c_egs:
      score = solve_result["expected_score"]
      hyp_str = ilasp.hypothesis_to_string(solve_result['hypothesis'])
      all_solutions.append((score, hyp_str))
      debug_print(f'Found solution (score {score})')

      new_constraint_body = map(lambda x: f'nge_HYP({x})', solve_result["hypothesis"])
      new_constraint = f':- {",".join(new_constraint_body)}.\\n'
      ilasp.cdilp.add_to_meta_program(new_constraint)""",
        output
    )

    output = re.sub(
        r"if solve_result:\n  print\(ilasp\.hypothesis_to_string\(solve_result\['hypothesis'\]\)\)\nelse:",
        r"""# Sort all collected solutions by score descending, take top n
top_solutions = sorted(all_solutions, key=lambda x: x[0], reverse=True)[:max_solutions]

if not top_solutions:""",
        output
    )

    output = re.sub(
        r"print\('UNSATISFIABLE'\)",
        r"""print('UNSATISFIABLE')
else:
  for i, (score, hyp_str) in enumerate(top_solutions, 1):
    print(f'%% Solution {i} (score {score})')
    print(hyp_str)""",
        output
    )

    return output

def append_pylasp_script(las_file, pylasp_script):
    program = read_file_lines(las_file)
    program = [pylasp_script] + program
    write_file(las_file, program)


def error_check_ILASP_output(output):
    """
    Refuse output that means the solver never ran.

    ILASP exits **0** when it cannot open its input file, writing the reason to
    stderr only, so neither the exit code nor stdout says anything is wrong.
    Without this check an empty result would be read as "the learner found no
    weakening" - a claim about the specification.

    FastLAS does not share that: a missing file exits 255, and UNSATISFIABLE is
    printed on stdout with exit 0, which is a verdict and must stay one.
    """
    asp_tool_name = 'FASTLAS' if FASTLAS else 'ILASP'
    if output == "Timeout":
        raise TimeoutError(f"{asp_tool_name} timed out during run!")
    if not output.strip():
        raise SolverInvocationError(
            f"{asp_tool_name} produced no output at all. It did not reach a "
            f"verdict - a task it solves prints solutions, and one it cannot "
            f"prints UNSATISFIABLE.")
    if "error" in output.lower():
        raise ModuleNotFoundError(output)


# TODO: Make it throw the error it returns on bad returns (i.e. syntax errors)
# TODO: check if spectra_file provided should be original version or fixed version
# TODO: don't rename inside of function, provide exact file names and assert their existence
@perf.timed_call("clingo")
def run_clingo(asp: str, n_models: int = 1) -> list[str]:
    asp_file = generate_temp_filename(ext=".lp")
    write_to_file(asp_file, asp)
    # Deleted as soon as clingo has read it: a search makes one per violation
    # check. Kept on failure, so the input to a run that went wrong can still be
    # inspected.
    try:
        output = run_clingo_raw(asp_file, n_models=n_models)
    except Exception:
        raise
    else:
        discard_temp_file(asp_file)
    output = output.split("\n")
    for i, line in enumerate(output):
        if len(line) > 100:
            output[i] = '\n'.join(line.split(" "))
    return output


SIGSEGV_EXIT = -11
ILASP_SEGFAULT_RETRIES = 50


def run_ILASP_raw(las_file, pylasp_integrated=False):
    """
    Runs ILASP on output from encode_ILASP.

    :param las_file: Path to original Spectra specification.
    :param pylasp_integrated: TODO
    :return: Path to file containing learned hypothesis.
    """

    if not pylasp_integrated and not FASTLAS:
        integrate_pylasp(las_file)

    if FASTLAS:
        cmd = create_cmd(["FastLAS", "--nopl", "--force-safety", las_file])
    else:
        cmd = create_cmd(['ILASP', las_file])
    # Both solvers exit 0 on success and 1 on a malformed task; FastLAS exits
    # 255 on a missing file. UNSATISFIABLE is exit 0 for both - a verdict, and
    # the FastLAS enumeration depends on receiving it rather than an exception.
    output = _run_learner(cmd)
    error_check_ILASP_output(output)
    return output


@perf.timed_call("learner", kind_of=lambda cmd: "fastlas" if FASTLAS else "ilasp")
def _run_learner(cmd) -> str:
    """
    Run the learner, running ILASP again if it segfaults.
    ILASP 4.4.0 occasionally segfaults on some tasks when pinned to one CPU. A
    crash leaves no output, and ILASP is deterministic, so running it again
    cannot change a result. FastLAS is left alone.
    """
    for attempt in range(1, ILASP_SEGFAULT_RETRIES + 1):
        try:
            return run_subprocess(cmd, timeout=learner_timeout(), ok_returncodes=(0,))
        except SolverInvocationError as e:
            if FASTLAS or e.returncode != SIGSEGV_EXIT:
                raise
            print(f"ILASP segfault, run {attempt} of {ILASP_SEGFAULT_RETRIES}", flush=True)
    return run_subprocess(cmd, timeout=learner_timeout(), ok_returncodes=(0,))


def learner_timeout() -> int:
    """
    Seconds a single learning task gets before it is abandoned.

    The default of 60 s is generous for small case studies and too tight for
    large ones, and a learner that times out looks like one that found no
    candidates. `SPEC_REPAIR_LEARNER_TIMEOUT` raises it; the paper's runs set it
    above the search's 1 h limit (`experiments/settings.sh`).
    """
    raw = os.environ.get("SPEC_REPAIR_LEARNER_TIMEOUT", "").strip()
    if not raw:
        return 60
    try:
        seconds = int(raw)
    except ValueError:
        raise ValueError(
            f"SPEC_REPAIR_LEARNER_TIMEOUT='{raw}' is not an integer.") from None
    if seconds < 1:
        raise ValueError(f"SPEC_REPAIR_LEARNER_TIMEOUT='{raw}' must be at least 1.")
    return seconds


def run_ILASP(las, pylasp_integrated=False):
    """
    Runs ILASP on output from encode_ILASP.

    :param las: Path to original Spectra specification.
    :param pylasp_integrated: TODO
    :return: Path to file containing learned hypothesis.
    """
    ilasp_file = generate_temp_filename(ext=".las")
    write_to_file(ilasp_file, las)
    output = run_ILASP_raw(ilasp_file, pylasp_integrated)
    # Kept when the learner fails: the task is the thing worth inspecting then,
    # and FastLASTaskError names this path in its message.
    discard_temp_file(ilasp_file)
    return output


def get_violations(asp, exp_type: Optional[ExpType] = None) -> list[str]:
    output = run_clingo(asp)
    if exp_type:
        return list(filter(re.compile(rf"violation_holds\(|{str(exp_type)}\(|entailed\(").search, output))
    else:
        return list(filter(re.compile(rf"violation_holds\(|entailed\(").search, output))
