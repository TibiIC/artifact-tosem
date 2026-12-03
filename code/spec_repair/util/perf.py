"""
What a run spends its time and memory on, one line per external call.

Every call to Spectra, Spot, clingo and the ILP learner passes through a function
decorated with `timed_call`, which prints

    PERF kind=<kind> seconds=<s> cached=<0|1> status=<ok|raised>

and adds the call to a per-kind total. At exit the totals are printed as
`PERFSUM` lines, followed by one `PERFMEM` line with the peak resident memory of
this process (which holds the JVM, so Spectra's heap and CUDD's native tables
count here), of the largest child process (ILASP, FastLAS, clingo, ltlfilt), and,
under Slurm, of the job's whole cgroup. It ends with the JVM's heap, when a JVM
ran: the sum of the heap pools' peaks (an upper bound on the heap's peak, since
the pools peak at different times), the old generation's peak (what survived
collection), and the maximum heap (`-Xmx`). The resident peak minus the heap is
then mostly CUDD's native BDD tables, which no heap setting bounds.

Kinds nest in one place: an unrealisable-core search first checks realisability,
so a `cores` call also contains a `realisability` call. Every other kind is
disjoint. The search's own timeline (nodes per depth, time to first solution)
is already in `progress.log` and is not repeated here.

`SPEC_REPAIR_PERF=0` silences the per-call lines; the totals are always printed.

Counts that are not calls (search iterations, candidates, solutions by step) are
kept with `count` and `set_count`, and printed at exit as `PERFCOUNT name=value`
lines, before `PERFMEM`. Like the totals, they are printed when the hour's SIGTERM
ends a run, so a search stopped by the cap still reports how far it got.
"""
import atexit
import functools
import os
import resource
import signal
import sys
import time
from collections import defaultdict
from typing import Callable, Dict, List, Optional

_PERF_ENV = "SPEC_REPAIR_PERF"

_totals: Dict[str, Dict[str, float]] = defaultdict(lambda: {"calls": 0, "cached": 0, "seconds": 0.0})
_counts: Dict[str, float] = {}


def _per_call_lines() -> bool:
    return os.environ.get(_PERF_ENV, "1").strip() != "0"


def record(kind: str, seconds: float, cached: bool = False, status: str = "ok") -> None:
    """Count one call of `kind`, and print its line."""
    total = _totals[kind]
    total["calls"] += 1
    total["cached"] += int(cached)
    total["seconds"] += seconds
    if _per_call_lines():
        print(f"PERF kind={kind} seconds={seconds:.3f} cached={int(cached)} status={status}", flush=True)


def timed_call(kind: str, kind_of: Optional[Callable[..., str]] = None):
    """
    Decorate a function that makes one external call of `kind`.

    `kind_of`, given the call's arguments, names the kind instead, for a function
    that runs more than one tool (the learner runs ILASP or FastLAS).
    """
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            name = kind_of(*args, **kwargs) if kind_of else kind
            started = time.perf_counter()
            status = "raised"
            try:
                result = fn(*args, **kwargs)
                status = "ok"
                return result
            finally:
                record(name, time.perf_counter() - started, status=status)
        return wrapper
    return decorate


def count(name: str, n: float = 1) -> None:
    """Add `n` to the count `name`."""
    _counts[name] = _counts.get(name, 0) + n


def set_count(name: str, value: float) -> None:
    _counts[name] = value


def counts() -> Dict[str, float]:
    """A copy of the counts so far."""
    return dict(_counts)


def totals() -> Dict[str, Dict[str, float]]:
    """A copy of the per-kind totals so far."""
    return {kind: dict(total) for kind, total in _totals.items()}


def reset() -> None:
    """Forget every call and count so far. For tests."""
    _totals.clear()
    _counts.clear()


def _maxrss_mb(who: int) -> float:
    # Linux reports kilobytes, macOS bytes.
    scale = 1 if sys.platform == "darwin" else 1024
    return resource.getrusage(who).ru_maxrss * scale / 2 ** 20


# Each returns named memory figures in MB, None when unknown. The JVM registers one.
_memory_probes: List[Callable[[], Dict[str, Optional[float]]]] = []
_frozen: Dict[str, Optional[float]] = {}


def register_memory_probe(probe: Callable[[], Dict[str, Optional[float]]]) -> None:
    _memory_probes.append(probe)


def freeze_memory_probes() -> None:
    """Read the probes now and keep the figures, for a source about to go away:
    the JVM is shut down by an atexit hook that may run before the summary."""
    _frozen.update(_read_probes())


def _read_probes() -> Dict[str, Optional[float]]:
    figures: Dict[str, Optional[float]] = {}
    for probe in _memory_probes:
        try:
            figures.update(probe())
        except Exception:  # never let reporting break a run
            pass
    return figures


def _cgroup_peak_mb() -> Optional[float]:
    """The peak memory of this process's cgroup (cgroup v2), which under Slurm is the job's."""
    try:
        with open("/proc/self/cgroup") as f:
            path = f.read().strip().split("\n")[0].split("::", 1)[1]
        with open(f"/sys/fs/cgroup{path}/memory.peak") as f:
            return int(f.read().strip()) / 2 ** 20
    except (OSError, IndexError, ValueError):
        return None


def summary_lines() -> list:
    lines = [f"PERFSUM kind={kind} calls={int(t['calls'])} cached={int(t['cached'])} "
             f"seconds={t['seconds']:.3f}" for kind, t in sorted(_totals.items())]
    lines += [f"PERFCOUNT {name}={_number(v)}" for name, v in sorted(_counts.items())]
    lines.append("PERFMEM " + memory_fields())
    return lines


def memory_fields() -> str:
    """The memory peaks so far, as `PERFMEM` prints them at exit. The progress
    reporter writes them into status.txt too: a search stuck in native code
    ignores SIGTERM and is killed, and never prints `PERFMEM`."""
    figures = {"self_maxrss_mb": _maxrss_mb(resource.RUSAGE_SELF),
               "children_maxrss_mb": _maxrss_mb(resource.RUSAGE_CHILDREN),
               "cgroup_peak_mb": _cgroup_peak_mb(), **_read_probes(), **_frozen}
    return " ".join(f"{name}={_mb(mb)}" for name, mb in figures.items())


def _number(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:.3f}"


def _mb(mb: Optional[float]) -> str:
    return "na" if mb is None else f"{mb:.1f}"


_printed = []


@atexit.register
def _print_summary() -> None:
    if not (_totals or _counts) or _printed:
        return
    _printed.append(True)
    for line in summary_lines():
        print(line, flush=True)


def _on_sigterm(signum, frame) -> None:
    # The run scripts end a search at its limit with `timeout --signal=TERM`,
    # which skips atexit. Print, then die of the same
    # signal, so the exit status is what it would have been.
    _print_summary()
    signal.signal(signum, signal.SIG_DFL)
    os.kill(os.getpid(), signum)


# Only where nobody else has claimed the signal.
if signal.getsignal(signal.SIGTERM) == signal.SIG_DFL:
    try:
        signal.signal(signal.SIGTERM, _on_sigterm)
    except ValueError:  # not the main thread
        pass
