"""After a blow that pushed the player out of reach: how long after the player is back in reach does the next attack begin?
"Reach" is where nine in ten of the case's left and right attacks began; the time starts at the clip's "a:" key.
An attack within 0.05 s is one decided on arrival; the others should come one Hold Timer of the style later.
Usage: python arrive.py LOG [...]     (jobs swap and rest)"""
import math, sys
from fights import load
from rule import BODY, STYLE
from powers import split


def waits(path):
    names, blows, _, places, stops = load(path)
    for c, name in names.items():
        body, style = split(name)
        w = blows.get(c, [])
        starts = sorted(b["d"] for b in w if b["mask"] in (1, 2))
        if body not in BODY or style not in STYLE or not starts:
            continue
        reach, key, out = starts[int(.9 * (len(starts) - 1))] + 1, min(k for k, _ in BODY[body][0]), []
        for a, b in zip(w, w[1:]):
            if a["mask"] not in (1, 2) or any(a["t"] <= m <= b["t"] for m in stops):
                continue
            way = [(q[0], math.hypot(q[1] - q[3], q[2] - q[4])) for q in places.get(c, []) if a["g"] + key <= q[0] <= b["g"]]
            if way and way[0][1] > reach:
                out.append(b["g"] - next((g for g, d in way if d <= reach), b["g"]))
        yield name, reach, STYLE[style], sorted(out)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        for name, reach, (chance, lo, hi), out in waits(path):
            late = [x for x in out if x > .05]
            print(f"{name:30} within {reach:3.0f} units, attack chance {chance:3}, Hold Timer {lo} to {hi} s: {len(out) - len(late):2} of {len(out):2} on arrival, the rest after", " ".join(f"{x:.2f}" for x in late) or "-")
