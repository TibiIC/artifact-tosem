from itertools import combinations


def _candidate_hitting_sets(sets):
    """
    Yield every hitting-set candidate for `sets`, in increasing size order.
    """
    universe = set().union(*sets)  # all elements appearing
    sets = list(sets)
    for size in range(1, len(universe) + 1):
        for combo in combinations(universe, size):
            candidate = set(combo)
            if is_hitting_set(candidate, sets):
                yield candidate


def first_minimal_hitting_set(sets):
    """
    Find the first minimal hitting set for a family of sets.
    `sets` is an iterable of sets (each containing hashable elements).
    Returns a set which hits all input sets, minimal in size.
    """
    for candidate in _candidate_hitting_sets(sets):
        return candidate
    return None  # no hitting set found (should not happen unless input is empty)


def is_hitting_set(candidate, sets):
    return all(candidate & s for s in sets)


def is_minimal(candidate, sets):
    # remove one element at a time and check if still hitting
    for elem in candidate:
        reduced = candidate - {elem}
        if reduced and is_hitting_set(reduced, sets):
            return False
    return True


def all_minimal_hitting_sets(sets):
    """
    Every minimal hitting set of `sets` (a family of sets of hashable elements),
    by Berge's incremental algorithm: the minimal hitting sets of the first k sets
    are extended to the (k+1)-th, and those that stop being minimal are dropped.

    The result is exactly the family the exhaustive search over every subset of
    the elements returns, but the work grows with the hitting sets found rather
    than with 2^|elements| (the unions of the 6.3 merges have 37-44 guarantees).
    Ordered by size, then by element names; [] when `sets` is empty or holds an
    empty set.
    """
    sets = {frozenset(s) for s in sets}
    if not sets:
        return []
    hitting = {frozenset()}
    for s in sorted(sets, key=len):
        kept = {h for h in hitting if h & s}
        kept_by_elem = {}
        for h in kept:
            for x in h:
                kept_by_elem.setdefault(x, []).append(h)
        # A kept set inside h | {e} must contain e, as h itself misses s.
        new = {h | {e} for h in hitting - kept for e in s}
        new = {c for c in new if not any(k <= c for x in c for k in kept_by_elem.get(x, ()))}
        minimal_new, new_by_elem = [], {}
        for c in sorted(new, key=len):
            if any(m < c for x in c for m in new_by_elem.get(x, ())):
                continue
            minimal_new.append(c)
            for x in c:
                new_by_elem.setdefault(x, []).append(c)
        hitting = kept | set(minimal_new)
    return [set(h) for h in sorted(hitting, key=lambda h: (len(h), sorted(map(str, h))))]
