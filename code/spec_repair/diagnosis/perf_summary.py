"""
One row per search, from the log the run writes for it.

A search's stdout carries three kinds of line that together say what it cost:

* the progress events (`[  12.3s] NODE   d1 n4 ...`, `SOLVED`, ...), with the
  elapsed time of each, from `ProgressReporter`;
* `ILPTASK end ... seconds=...`, one per ILP task;
* `PERF kind=... seconds=... cached=...`, one per external call, and at exit the
  `PERFSUM` totals and the `PERFMEM` peaks (`spec_repair.util.perf`).

The per-kind totals are rebuilt from the `PERF` lines, so a search killed before
it printed `PERFSUM` still has them. Only its memory peak is lost then.
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, Optional

_EVENT = re.compile(r"^\[\s*([\d.]+)s\]\s+(\w+)\s+(.*)$")
_NODE_DEPTH = re.compile(r"\bd(\d+)\b")
_PERF = re.compile(r"^PERF kind=(\S+) seconds=([\d.]+) cached=([01]) status=(\w+)")
_PERFMEM = re.compile(r"^PERFMEM self_maxrss_mb=([\d.]+) children_maxrss_mb=([\d.]+) cgroup_peak_mb=(\S+)"
                      r"(?: jvm_heap_peak_mb=(\S+) jvm_old_peak_mb=(\S+) jvm_heap_max_mb=(\S+))?")
_ILPTASK = re.compile(r"^ILPTASK end .*\bkind=(\w+)\b.*\bseconds=([\d.]+)")


@dataclass
class SearchCost:
    nodes: int = 0
    max_depth: int = -1
    nodes_per_depth: Dict[int, int] = field(default_factory=dict)
    solved_events: int = 0
    first_solution_s: Optional[float] = None
    last_event_s: float = 0.0
    calls: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    cached: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    seconds: Dict[str, float] = field(default_factory=lambda: defaultdict(float))
    ilp_tasks: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    ilp_seconds: Dict[str, float] = field(default_factory=lambda: defaultdict(float))
    self_maxrss_mb: Optional[float] = None
    children_maxrss_mb: Optional[float] = None
    cgroup_peak_mb: Optional[float] = None
    jvm_heap_peak_mb: Optional[float] = None
    jvm_old_peak_mb: Optional[float] = None
    jvm_heap_max_mb: Optional[float] = None


def parse_search_log(text: str) -> SearchCost:
    cost = SearchCost()
    per_depth: Dict[int, int] = defaultdict(int)
    for line in text.splitlines():
        m = _EVENT.match(line)
        if m:
            t, kind, detail = float(m.group(1)), m.group(2), m.group(3)
            cost.last_event_s = max(cost.last_event_s, t)
            if kind == "NODE":
                cost.nodes += 1
                d = _NODE_DEPTH.search(detail)
                if d:
                    depth = int(d.group(1))
                    per_depth[depth] += 1
                    cost.max_depth = max(cost.max_depth, depth)
            elif kind == "SOLVED":
                cost.solved_events += 1
                if cost.first_solution_s is None:
                    cost.first_solution_s = t
            continue
        m = _PERF.match(line)
        if m:
            kind = m.group(1)
            cost.calls[kind] += 1
            cost.cached[kind] += int(m.group(3))
            cost.seconds[kind] += float(m.group(2))
            continue
        m = _ILPTASK.match(line)
        if m:
            cost.ilp_tasks[m.group(1)] += 1
            cost.ilp_seconds[m.group(1)] += float(m.group(2))
            continue
        m = _PERFMEM.match(line)
        if m:
            cost.self_maxrss_mb = float(m.group(1))
            cost.children_maxrss_mb = float(m.group(2))
            figure = lambda g: None if g in (None, "na") else float(g)
            cost.cgroup_peak_mb = figure(m.group(3))
            cost.jvm_heap_peak_mb, cost.jvm_old_peak_mb, cost.jvm_heap_max_mb = map(figure, m.group(4, 5, 6))
    cost.nodes_per_depth = dict(sorted(per_depth.items()))
    return cost
