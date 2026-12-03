"""
Greedy representative scans that survive being killed.

Both uniqueness filters in the post-processing - `filter_then_merge`'s stage 1
and the five-step pipeline's step 2b - are the same loop: walk the candidates in
order and keep each one that is not equivalent to anything kept so far. The
result is the first-seen member of every equivalence class, so it depends only
on the candidate order and the equivalence, never on timing.

On large pools that loop runs for days, so losing its state to a killed
process is expensive. This module gives the loop two ways back:

**Checkpoint.** The kept indices are written to a JSON file as the scan goes
(atomically, at most every `save_every` seconds) together with a fingerprint of
the candidate list, and a rerun resumes from it. A checkpoint for a different
candidate list is refused, not ignored - the result depends on order, so
resuming across a changed pool would produce a set no single run produces.

**Replay from progress lines.** A killed run's log still says, every minute,
how many candidates it had compared and how many it had kept. Between two such
lines `(n1, k1)` and `(n2, k2)`, exactly `k2 - k1` of the `n2 - n1` candidates
were new. When that is none of them, all were duplicates; when it is all of
them, all were new. Either way nothing needs checking. Only a *mixed* interval
does, and even there the count finishes it: once the new ones are found the rest
are duplicates, and once the duplicates are found the rest are new. Late in a
scan - where one candidate costs minutes - the intervals are one or two
candidates wide, so most mixed ones cost at most a single check.

The replay is only as good as the log, so it is checked twice: against the
checkpoint (every log point the checkpoint covers must agree with the count the
checkpoint implies) and, optionally, by re-testing a sample of the duplicates it
inferred.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

# Both progress formats in use: filter_then_merge's "...N/T compared, K kept"
# and five_step's "...N/T compared, K semantic class(es)".
_PROGRESS = re.compile(r"\.\.\.(\d+)/(\d+) compared, (\d+) (?:kept|semantic class)")


class ScanReplayError(Exception):
    """A checkpoint or progress log does not describe this candidate list."""


def pool_fingerprint(items: Sequence, key: Callable[[object], str]) -> str:
    """Identifies the exact candidate list, order included."""
    h = hashlib.sha256()
    for item in items:
        h.update(key(item).encode())
        h.update(b"\0")
    return h.hexdigest()


def parse_progress_log(path: str, total: int) -> Dict[int, int]:
    """
    `{compared: kept}` from one log's progress lines over `total` candidates.

    Lines for any other total are skipped, so a log that also holds a run over
    a different pool contributes only what belongs to this one. Two lines that
    disagree about the same point mean the log mixes two different scans, and
    that is raised rather than guessed around.
    """
    points: Dict[int, int] = {}
    with open(path, errors="replace") as f:
        for line in f:
            m = _PROGRESS.search(line)
            if not m or int(m.group(2)) != total:
                continue
            n, k = int(m.group(1)), int(m.group(3))
            if points.get(n, k) != k:
                raise ScanReplayError(f"{path}: two different counts at {n}/{total}")
            points[n] = k
    return points


def merge_guides(guides: Iterable[Dict[int, int]]) -> Dict[int, int]:
    """
    One guide from several logs of scans over the same candidate list.

    Checked for the two things any single greedy scan satisfies: agreement at
    shared points, and between any two points `0 <= k2 - k1 <= n2 - n1`.
    """
    merged: Dict[int, int] = {0: 0}
    for guide in guides:
        for n, k in guide.items():
            if merged.get(n, k) != k:
                raise ScanReplayError(f"guides disagree at {n}: {merged[n]} vs {k}")
            merged[n] = k
    ns = sorted(merged)
    for a, b in zip(ns, ns[1:]):
        if not 0 <= merged[b] - merged[a] <= b - a:
            raise ScanReplayError(f"impossible counts between {a} and {b}")
    return merged


class ScanCheckpoint:
    """The kept indices of a scan in progress, on disk."""

    def __init__(self, path: str, fingerprint: str):
        self.path = path
        self.fingerprint = fingerprint

    def load(self) -> Tuple[int, List[int], dict]:
        """(compared, kept indices, extra) - or (0, [], {}) if there is none."""
        if not os.path.exists(self.path):
            return 0, [], {}
        with open(self.path) as f:
            data = json.load(f)
        if data["fingerprint"] != self.fingerprint:
            raise ScanReplayError(
                f"checkpoint {self.path} was made for a different candidate "
                f"list; move it aside to start this scan afresh")
        # Older checkpoints keep the timed-out checks at the top level rather
        # than under "extra".
        extra = data.get("extra", {"undecided": data.get("undecided", [])})
        return data["compared"], data["kept"], extra

    def save(self, compared: int, kept_idx: List[int], extra: Optional[dict] = None):
        # Written aside and renamed, so a kill mid-write leaves the previous
        # checkpoint whole rather than a truncated one.
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"fingerprint": self.fingerprint, "compared": compared,
                       "kept": kept_idx, "extra": extra or {}}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)


def greedy_representatives(
        items: Sequence,
        seen_in: Callable[[object, List], bool],
        checkpoint: Optional[ScanCheckpoint] = None,
        guide: Optional[Dict[int, int]] = None,
        on_progress: Optional[Callable[[int, int, int], None]] = None,
        extra: Optional[Callable[[], dict]] = None,
        restore_extra: Optional[Callable[[dict], None]] = None,
        save_every: float = 60.0,
        verify_inferred: int = 0,
        log: Callable[[str], None] = print,
) -> List:
    """
    The first-seen member of every class, in order: `items[i]` is kept iff
    `seen_in(items[i], kept_so_far)` is False.

    :param checkpoint: resumed from if present, and kept up to date.
    :param guide: `{compared: kept}` from the logs of earlier scans over the same
        list (see `parse_progress_log`, `merge_guides`); intervals it settles are
        not checked.
    :param on_progress: called with `(compared, total, kept)` after every item;
        the caller decides what to print.
    :param extra: state of the caller's own to store in the checkpoint (e.g. the
        checks that timed out), handed back through `restore_extra` on resume.
    :param verify_inferred: re-test this many randomly chosen inferred
        duplicates at the end, and raise if any is not one.
    """
    total = len(items)
    kept_idx: List[int] = []
    done = 0
    if checkpoint is not None:
        done, kept_idx, saved_extra = checkpoint.load()
        if done and restore_extra is not None:
            restore_extra(saved_extra)
        if done:
            log(f"         resuming from {checkpoint.path}: {done}/{total} "
                f"compared, {len(kept_idx)} kept")
    kept = [items[i] for i in kept_idx]

    guide = {n: k for n, k in (guide or {}).items() if n <= total}
    if guide:
        # Every log point the checkpoint already covers must agree with it: the
        # cheapest possible proof that the logs are about this candidate list.
        import bisect
        for n, k in guide.items():
            if n <= done and bisect.bisect_left(kept_idx, n) != k:
                raise ScanReplayError(
                    f"log says {k} kept after {n}, checkpoint implies "
                    f"{bisect.bisect_left(kept_idx, n)}")
        points = sorted(n for n in guide if n > done)
        if points:
            log(f"         replaying {points[-1] - done} candidate(s) guided by "
                f"{len(points)} logged point(s)")
    else:
        points = []

    last_save = time.time()
    inferred_duplicates: List[int] = []
    checks = 0

    def after(n: int):
        nonlocal last_save
        if on_progress is not None:
            on_progress(n, total, len(kept))
        if checkpoint is not None and time.time() - last_save >= save_every:
            checkpoint.save(n, kept_idx, extra() if extra else None)
            last_save = time.time()

    def take(i: int):
        kept.append(items[i])
        kept_idx.append(i)

    # Guided region: interval by interval between logged points.
    for end in points:
        new = guide[end] - len(kept)
        width = end - done
        if not 0 <= new <= width:
            raise ScanReplayError(f"log point {end} needs {new} new of {width}")
        for i in range(done, end):
            left = end - i
            if new == 0:
                inferred_duplicates.append(i)
            elif new == left:
                take(i)
                new -= 1
            else:
                checks += 1
                if not seen_in(items[i], kept):
                    take(i)
                    new -= 1
            after(i + 1)
        done = end

    if points:
        log(f"         replay reached {done}/{total} with {len(kept)} kept, "
            f"{checks} check(s) made, {done - checks} settled by the logs")

    # Unguided remainder: the plain scan.
    for i in range(done, total):
        if not seen_in(items[i], kept):
            take(i)
        after(i + 1)

    if checkpoint is not None:
        checkpoint.save(total, kept_idx, extra() if extra else None)

    if verify_inferred and inferred_duplicates:
        import bisect
        sample = random.Random(0).sample(
            inferred_duplicates, min(verify_inferred, len(inferred_duplicates)))
        for i in sample:
            before = [items[j] for j in kept_idx[:bisect.bisect_left(kept_idx, i)]]
            if not seen_in(items[i], before):
                raise ScanReplayError(
                    f"candidate {i} was inferred a duplicate from the logs but "
                    f"is not equivalent to anything kept before it")
        log(f"         verified {len(sample)} inferred duplicate(s)")
    return kept
