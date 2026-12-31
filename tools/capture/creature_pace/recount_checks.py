"""What stands behind recount.py's counts: how far they depend on where reach is drawn, the share by the style's attack chance, and the blows drawn for reading by hand.
Usage: python recount_checks.py ranges LOG [...]     each row with reach 10 units shorter, as in recount.py (2 more than the farthest attack), and 10 units longer
       python recount_checks.py chance LOG [...]     the player put back every frame, by the attack chance of the creature's combat style
       python recount_checks.py sample SWAP REST PIN FRESH     17 blows by chance, more of them near the key or near the edge of reach (counts/by-hand.txt)"""
import collections, random, sys
from powers import split
from recount import read
from rule import STYLE


def reaches(rows):
    out = collections.defaultdict(float)
    for r in rows:
        out[r["body"]] = max(out[r["body"]], r["began"])
    return out


def count(rows, reach, more):
    near = [r for r in rows if r["apart"] <= reach[r["body"]] + more]
    return sum(r["gap"] <= r["key"] + .1 for r in near), len(near)


if __name__ == "__main__":
    rows = [r for path in sys.argv[2:] for r in read(path) if r["apart"] is not None]
    if sys.argv[1] == "sample":
        free = [r for r in rows if not r["held"] and not r["fence"] and "fresh" not in r["log"]]
        near = [r for r in free if abs(r["gap"] - r["key"]) < .35 or r["apart"] < 320 and r["body"] in ("Green Gecko", "Deathclaw")]
        rnd = random.Random(20261231)
        for r in rnd.sample([r for r in free if r not in near], 3) + rnd.sample(near, 6) + rnd.sample([r for r in rows if r["held"]], 5) + rnd.sample([r for r in rows if r["fence"]], 3):
            print(f"{r['log'].split('-')[-2]} lines {r['line']}-{r['next']} {r['name']}")
        sys.exit()
    rows = [r for r in rows if r["moved"] is not None]
    reach = reaches(rows)
    if sys.argv[1] == "ranges":
        for name, sel in (("free, moved 20 units or more", lambda r: not r["held"] and not r["fence"] and r["moved"] >= 20), ("free, moved less", lambda r: not r["held"] and not r["fence"] and r["moved"] < 20),
                          ("put back every frame", lambda r: r["held"]), ("at the fence", lambda r: r["fence"])):
            some = [r for r in rows if sel(r)]
            if some:
                print(f"{name:30}" + "   ".join(f"{more:+3} units: {h:3} of {n:3} ({100 * h / max(n, 1):.0f} %)" for more in (-10, 2, 10) for h, n in [count(some, reach, more)]))
    else:
        groups = collections.defaultdict(list)
        for r in rows:
            style = split(r["name"])[1]
            if r["held"] and style in STYLE:
                groups[STYLE[style][0]].append(r)
        for chance, some in sorted(groups.items()):
            h, n = count(some, reach, 2)
            print(f"attack chance {chance:3}: went on {h:3} of {n:3} ({100 * h / n:.0f} %)")
