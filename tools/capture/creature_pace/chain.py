"""How often a blow found the player in reach at its clip's "a:" key and the next one began there (within 0.2 s of the key), counted two ways:
"all": every blow counts, power attacks too, and reach is the distance nine in ten of the case's attacks of any kind began within;
"ordinary": only left and right attacks count, and reach is the same share of those attacks alone.
Usage: python chain_two_ways.py LOG [...]"""
import math, sys
from fights import at_key, load
from powers import split
from replay import BODY, STYLE
total = {}
for path in sys.argv[1:]:
    names, blows, _, places, stops = load(path)
    for c, name in names.items():
        body, style = split(name)
        if body not in BODY or style not in STYLE:
            continue
        w, key, row = blows.get(c, []), min(BODY[body][0])[0], []
        for way in ("all", "ordinary"):
            ok = lambda b: way == "all" or b["mask"] in (1, 2)
            d = sorted(b["d"] for b in w if ok(b))
            if not d:
                continue
            reach, hit, n = d[int(.9 * (len(d) - 1))], 0, 0
            for a, z in zip(w, w[1:]):
                if not ok(a) or any(a["t"] <= m <= z["t"] for m in stops):
                    continue
                at = at_key([p for p in places.get(c, []) if a["g"] <= p[0] <= z["g"]], a["g"], key)
                if at and math.hypot(at[1] - at[3], at[2] - at[4]) <= reach:
                    n += 1
                    hit += z["g"] - a["g"] <= key + .2
            row.append(f"{way}: reach {reach:3.0f}, {hit:2} of {n:2}")
            t = total.setdefault(("held" if name.endswith("pinned") else "free", way), [0, 0])
            t[0] += hit; t[1] += n
        print(f"{name:40} chance {STYLE[style][0]:3}   " + "   ".join(row))
for k, (h, n) in total.items():
    print(*k, f"{h} of {n} ({100 * h / max(n, 1):.0f} %)")
