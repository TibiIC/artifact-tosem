"""Per right-hand formula r of a flipped direction: does /\\L imply r under trunc / inf? (thesis session 11 Dec; read-only)
    python3 tvi_culprit.py <left.spectra> <left_theirs 0|1> <right.spectra> <right_theirs 0|1> <asm|gar>"""
import sys, subprocess
sys.argv, A = sys.argv[:1], sys.argv[1:]
sys.argv += ["/tmp", "1", "x"]
exec(open("/vol/bitbucket/tg4018/tvi_2026-12-11/tvi.py").read().split("key = lambda job")[0])
L = load(A[0], A[1] == "1")[A[4]]; R = load(A[2], A[3] == "1")[A[4]]
print("LEFT", len(L)); [print("  ", f) for f in L]
print("RIGHT", len(R)); [print("  ", f) for f in R]
for r in R:
    t, i = decide((L, (r,), "trunc"))[1]["holds"], decide((L, (r,), "inf"))[1]["holds"]
    if not (t and i):
        print(f"trunc={t} inf={i}  {r}")
        if not t and i:
            print("   witness", wlen(witness((L, (r,), "trunc"))[1]))
