"""Whether the pace holds at 60 frames a second: the mean gap and the push after a blow, job sixty beside the same cases of job swap.
Usage: python sixty.py SWAP_LOG SIXTY_LOG
A difference counts as real from LIMIT on. Fixed before job sixty ran."""
import math, statistics as st, sys
from fights import load
LIMIT = {"Gecko": (.30, 15), "Deathclaw": (.20, 40)}   # seconds, units


def case(path, name):
    names, blows, _, _, stops = load(path)
    c = next(k for k, v in names.items() if v == name)
    w = []
    for line in open(path, encoding="latin-1"):
        p = line.strip().split("|")
        if p[0] == "BLOW" and p[2] == c:
            w.append((float(p[1]), float(p[7]), float(p[5]), float(p[6])))
    pairs = [(a, b) for a, b in zip(w, w[1:]) if not any(a[0] <= m <= b[0] for m in stops)]
    gaps = [b[1] - a[1] for a, b in pairs]
    return dict(n=len(gaps), gap=st.mean(gaps), se=st.stdev(gaps) / len(gaps) ** .5, push=st.median(math.dist(a[2:], b[2:]) for a, b in pairs), clock=(w[-1][1] - w[0][1]) / (w[-1][0] - w[0][0]))


def rates(path):
    f = [line.strip().split("|") for line in open(path, encoding="latin-1") if line.startswith("FPS|")]
    ends = [line.strip().split("|") for line in open(path, encoding="latin-1") if line.startswith(("CASE|", "END|"))]
    out = {}
    for a, b in zip(ends[::2], ends[1::2]):
        out[a[3]] = [float(x[3]) for x in f if float(a[1]) <= float(x[1]) <= float(b[1])]
    return out


if __name__ == "__main__":
    fps = rates(sys.argv[2])
    for name, (sec, units) in LIMIT.items():
        a, b, r = case(sys.argv[1], name), case(sys.argv[2], name), sorted(fps[name])
        ok = 55 <= st.mean(r) <= 65 and abs(b["clock"] - 1) < .05
        print(f"{name}: {st.mean(r):.0f} frames a second ({r[0]:.0f} to {r[-1]:.0f}), game clock {b['clock']:.2f} times real time" + ("" if ok else ": NOT A VALID RUN"))
        print(f"   mean gap {a['gap']:.2f} +- {a['se']:.2f} s ({a['n']}) in swap, {b['gap']:.2f} +- {b['se']:.2f} s ({b['n']}) at 60: {'REAL DIFFERENCE' if abs(a['gap'] - b['gap']) >= sec else 'no difference'} (limit {sec:.2f})")
        print(f"   median push {a['push']:.0f} units in swap, {b['push']:.0f} at 60: {'REAL DIFFERENCE' if abs(a['push'] - b['push']) >= units else 'no difference'} (limit {units})")
