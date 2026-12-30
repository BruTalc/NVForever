"""How fast a creature moves on its way back to a player its attack pushed out of reach, while its swing still plays and after it.
Of the gaps after a left or right attack with the player out of reach at the clip's "a:" key: the median, over the gaps, of the
creature's speed from 0.1 s after the key to the swing's end (clip + settle), and of its speed from 0.05 s after that until the
player is in reach. Only gaps with both parts at least 0.05 s long count.
Usage: python walkback.py LOG [...]     (free cases: jobs swap and rest)"""
import math, statistics as st, sys
from fights import load
from powers import split
from replay import BODY, REACH


def speed(way, lo, hi):
    w = [q for q in way if lo <= q[0] <= hi]
    if len(w) < 2 or w[-1][0] - w[0][0] < .05:
        return None
    return sum(math.dist(p[1:3], q[1:3]) for p, q in zip(w, w[1:])) / (w[-1][0] - w[0][0])


def walkback(path):
    names, blows, _, places, stops = load(path)
    for c, name in names.items():
        body, _ = split(name)
        if body not in REACH or name.endswith("pinned"):
            continue
        clips, _, _, settle = BODY[body]
        key, end = min(clips)
        out = []
        for a, b in zip(blows.get(c, []), blows.get(c, [])[1:]):
            if a["mask"] not in (1, 2) or any(a["t"] <= m <= b["t"] for m in stops):
                continue
            way = [(q[0] - a["g"], q[1], q[2], math.hypot(q[1] - q[3], q[2] - q[4])) for q in places.get(c, []) if a["g"] <= q[0] <= b["g"]]
            at_key = next((q[3] for q in way if q[0] >= key), 0)
            there = next((q[0] for q in way if q[0] >= key and q[3] <= REACH[body] + 2), b["g"] - a["g"])
            during, after = speed(way, key + .1, end + settle), speed(way, end + settle + .05, there)
            if at_key > REACH[body] + 2 and during is not None and after is not None:
                out.append((during, after))
        yield name, out


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print("==", path.split("/")[-1])
        for name, out in walkback(path):
            if len(out) > 2:
                print(f"{name:32}{len(out):4} gaps, {st.median(d for d, _ in out):4.0f} units/s until the swing's end, {st.median(a for _, a in out):4.0f} after it")
