"""
The outcome classes of Section 6.1.4, used for RQ1 (Phi_l vs the trivial solutions) and RQ2
(Phi_l vs Phi_b, Buckworth et al.'s answers that are solutions of our problem).

rel[(l, x)] is the preference between learned l and the other specification x:
"left" (l preferred), "right" (x preferred), "equiv", "incomparable".
The class is success, or else better or equivalent, when one holds, and otherwise overshoot, failure, or both
("overshoot and failure"), as in the paper:
  success               every x has some l preferred to it   (forall x exists l. l < x)
  better or equivalent  every x has some l preferred or equivalent to it
  overshoot             some x is preferred to some l
  failure               some x is incomparable to every l
Per-pair verdicts stay in the raw data.
"""


def classify(learned, others, rel):
    if not learned or not others:
        return ""
    success = all(any(rel[(l, x)] == "left" for l in learned) for x in others)
    better = all(any(rel[(l, x)] in ("left", "equiv") for l in learned) for x in others)
    overshoot = any(rel[(l, x)] == "right" for l in learned for x in others)
    failure = any(all(rel[(l, x)] == "incomparable" for l in learned) for x in others)
    for name, holds in (("success", success), ("better or equivalent", better)):
        if holds:
            return name
    if overshoot and failure:
        return "overshoot and failure"
    if overshoot:
        return "overshoot"
    if failure:
        return "failure"
    return "none of the four"


if __name__ == "__main__":
    L, X = ["a", "b"], ["x", "y"]
    r = {("a", "x"): "left", ("a", "y"): "left", ("b", "x"): "left", ("b", "y"): "left"}
    assert classify(L, X, r) == "success"
    r[("b", "y")] = "right"
    assert classify(L, X, r) == "success"
    r = {("a", "x"): "equiv", ("a", "y"): "incomparable", ("b", "x"): "incomparable", ("b", "y"): "incomparable"}
    assert classify(L, X, r) == "failure"
    r[("b", "y")] = "right"
    assert classify(L, X, r) == "overshoot"
    r = {("a", "x"): "equiv", ("a", "y"): "left", ("b", "x"): "incomparable", ("b", "y"): "incomparable"}
    assert classify(L, X, r) == "better or equivalent"
    print("classify: ok")
