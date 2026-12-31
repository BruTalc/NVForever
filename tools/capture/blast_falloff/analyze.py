"""Read the logs of the blast falloff runs and print every blast: where it was, and the share of its damage the target lost.

Usage: python analyze.py LOG [LOG ...]
Offsets are the explosion's place less the target's feet, both as logged. "feet" is the straight distance between the two.
The share is the Health lost over the explosion's damage; "base" is the same for JIP's damage before armor. A dash: no hit.
"""
import math
import sys
from pathlib import Path

KEEP = ("RUN", "JIP", "CHECK", "FAIL", "SIZE", "DONE")


def read(path):
    """The cases by number, each with its blasts in order, and the lines worth showing."""
    cases, shown, last = {}, [], None
    for line in Path(path).read_text(encoding="latin-1").splitlines():
        k, *p = line.strip().split("|")
        if k in KEEP:
            shown.append(" ".join([k, *p]))
        elif k == "CASE":
            cases[int(p[1])] = dict(name=p[2], blasts={}, ended=False)
        elif k == "BLAST":
            v = [float(x) for x in p[4:]]
            # Without a reference back from PlaceAtMe the explosion's place is the marker's.
            at = v[8:11] if any(v[8:11]) else v[5:8]
            cases[int(p[1])]["blasts"][int(p[2]), int(p[3])] = dict(damage=v[0], radius=v[1], off=[a - b for a, b in zip(at, v[2:5])], lost=0.0, base=0.0, hits=0,
                                                                   slip=math.dist(at, v[5:8]), feet=v[2:5])
        elif k == "HIT":
            last = cases[int(p[1])]["blasts"].get((int(p[2]), int(p[3])))
            if last:
                last["lost"] += float(p[6])
                last["hits"] += 1
        elif k == "MORE" and last:
            last["base"], last["crit"] = float(p[2]), int(float(p[0]))
        elif k == "END":
            cases[int(p[1])]["ended"] = True
    return cases, shown


def not_valid(case):
    if not case["ended"]:
        return "not finished"
    if not any(b["hits"] for b in case["blasts"].values()):
        return "no blast hit"
    return None


def verdict(log):
    cases, shown = read(log)
    bad = [f"{c['name']} ({why})" for c in cases.values() if (why := not_valid(c))]
    failed = sum(x.startswith("FAIL ") for x in shown)
    return f"{len(cases) - len(bad)} cases valid, {failed} left out by a failed check, {len(bad)} NOT VALID" + (": " + "; ".join(bad) if bad else "")


def report(case):
    print(f"\n{case['name']}" + (f"   NOT VALID: {why}" if (why := not_valid(case)) else ""))
    sweep = None
    for (k, _), b in case["blasts"].items():
        if k != sweep:
            sweep = k
            print("  sweep   east  north     up |   feet | share   base | remarks")
        notes = [f"{b['hits']} losses"] * (b["hits"] > 1) + [f"explosion {b['slip']:.1f} from the marker"] * (b["slip"] > 1) + ["critical"] * bool(b.get("crit"))
        got = f"{b['lost'] / b['damage']:.4f} {b['base'] / b['damage']:.4f}" if b["hits"] else "    -      -"
        print(f"  {k:5} {b['off'][0]:6.1f} {b['off'][1]:6.1f} {b['off'][2]:6.1f} | {math.hypot(*b['off']):6.1f} | {got} | {', '.join(notes)}")


def main(paths):
    for path in paths:
        cases, shown = read(path)
        print("==", Path(path).name)
        print("\n".join(shown))
        for c in cases.values():
            report(c)


if __name__ == "__main__":
    main(sys.argv[1:] or sys.exit(__doc__))
