"""The "ordinary" count of chain.py, split by whether the blow moved the player: a player stuck against something stays in reach.
A blow moved the player when they were at least 20 units from where it began by the next one. Free cases (jobs swap and rest).
Usage: python stuck.py LOG [...]"""
import math, sys
from fights import load
from powers import split
from replay import BODY, STYLE
total = {}
for path in sys.argv[1:]:
    names, blows, _, places, stops = load(path)
    for c, name in names.items():
        body, style = split(name)
        if body not in BODY or style not in STYLE or name.endswith("pinned"):
            continue
        w, key, n = blows.get(c, []), min(BODY[body][0])[0], {}
        d = sorted(b["d"] for b in w if b["mask"] in (1, 2))
        if not d:
            continue
        reach = d[int(.9 * (len(d) - 1))]
        for a, z in zip(w, w[1:]):
            way = [p for p in places.get(c, []) if a["g"] <= p[0] <= z["g"]]
            if a["mask"] not in (1, 2) or len(way) < 2 or any(a["t"] <= m <= z["t"] for m in stops):
                continue
            moved = math.dist(way[0][3:5], way[-1][3:5]) >= 20
            at = next((p for p in way if p[0] >= a["g"] + key - .02), None)
            t = n.setdefault(moved, [0, 0, 0, []])
            t[2] += 1
            t[3].append(way[-1][3:5])
            if at and math.hypot(at[1] - at[3], at[2] - at[4]) <= reach:
                t[1] += 1
                t[0] += z["g"] - a["g"] <= key + .2
        for moved, (hit, inside, blow, at) in sorted(n.items(), reverse=True):
            u = total.setdefault(moved, [0, 0, 0])
            for i, v in enumerate((hit, inside, blow)):
                u[i] += v
            where = "" if moved else f"; at ({at[0][0]:.0f}, {at[0][1]:.0f}) to ({at[-1][0]:.0f}, {at[-1][1]:.0f})"
            if inside or not moved:
                print(f"{name:32}{'moved' if moved else 'not moved':10} {blow:3} blows, in reach at the key {inside:2}, went on {hit:2}{where}")
for moved, (hit, inside, blow) in total.items():
    print("player moved" if moved else "player not moved", f"{blow} blows, in reach at the key {inside}, went on {hit}")
