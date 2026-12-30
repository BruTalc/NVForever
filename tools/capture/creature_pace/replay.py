"""The rule of docs/spec-notes/combat-rules.md §10.2.1 replayed on a log: where the player really was, the rule's next attack.
For each gap: the first moment from the clip's "a:" key on (a power attack: from its swing's end) with the player in reach, as the
log's positions have it. There the creature attacks with its style's chance, else one Hold Timer later; a power attack that ends in
reach always holds. "Reach" (REACH) is as far as the original began left and right attacks with that body, read from the same logs:
one number per body is taken from the data here. "Farthest" is that distance in this case alone. For a build's log, "beyond" counts
the left and right attacks that began more than 10 units outside REACH; for the original's own logs it is 0 by definition.
Usage: python replay.py LOG [...]     (free cases: jobs swap and rest)"""
import math, random, statistics as st, sys
from fights import load
from powers import split
from rule import BODY, STYLE
# units, from counts/powers.txt (the farthest left or right attack of the body in the original)
REACH = {"Gecko": 84, "Green Gecko": 287, "Fire Gecko": 241, "Deathclaw": 304, "Giant Radscorpion": 211, "Cazador": 182, "Mole Rat": 112, "Giant Rat": 90, "Night Stalker": 134}
BODY = BODY | {"Fire Gecko": ([(.53, 1.)], [1.5], 65, .2)}
STYLE = STYLE | {"Fire Gecko": (70, .1, .35)}


def replay(path, n=400):
    names, blows, _, places, stops = load(path)
    r = random.Random(1)
    for c, name in names.items():
        body, style = split(name)
        if body not in REACH or style not in STYLE or name.endswith("pinned"):
            continue
        (clips, powers, skill, settle), (attack, lo, hi) = BODY[body], STYLE[style]
        p, reach, w = attack + 5 + 20 * skill / 100, REACH[body], blows.get(c, [])
        real, model = [], []
        for a, b in zip(w, w[1:]):
            if any(a["t"] <= m <= b["t"] for m in stops):
                continue
            real.append(b["g"] - a["g"])
            power = bool(a["mask"] and a["mask"] >> 22 & 1)
            key, end = (max(powers), max(powers)) if power else min(clips)
            way = [(q[0] - a["g"], math.hypot(q[1] - q[3], q[2] - q[4])) for q in places.get(c, []) if a["g"] <= q[0] <= b["g"]]
            back = next((t for t, d in way if t >= key - .02 and d <= reach + 2), real[-1])
            for _ in range(n):
                t = back
                if (power and back < end + .05) or r.random() * 100 >= p:
                    t += max(r.uniform(lo, hi), .1)
                model.append(t if t < end else max(t, end + settle))
        far = [b["d"] for b in w if b["mask"] in (1, 2)]
        yield name, real, model, far, sum(1 for d in far if d > reach + 10)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print("==", path.split("/")[-1])
        err = []
        for name, real, model, far, beyond in replay(path):
            err.append(st.mean(model) - st.mean(real))
            print(f"{name:32}{len(real):4} gaps, mean {st.mean(real):5.2f} +- {st.stdev(real) / len(real) ** .5:.2f} s, the rule {st.mean(model):5.2f} s ({err[-1]:+.2f}); farthest left or right attack {max(far, default=0):.0f} units, beyond {beyond} of {len(far)}")
        print(f"root mean square error {(sum(e * e for e in err) / len(err)) ** .5:.2f} s")
