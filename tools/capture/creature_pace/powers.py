"""How often a creature's attack is a power attack, by where the player is, beside the rule of docs/spec-notes/combat-rules.md §10.2.2.
Within reach: the style's Power Attack % Chance (plus 5, the fatigue modifier) when the creature has a clip, other than the forward one, that the style
gives a share; else never. Beyond reach: only the forward one, its lunge. "Within reach" is as far as the case's ordinary attacks began.
Usage: python powers.py LOG [...]"""
import sys
from fights import load
# the h2hattack...power.kf clips of each body beside the forward one, which they all have [Fallout - Meshes.bsa]
CLIPS = dict.fromkeys(("Gecko", "Green Gecko", "Fire Gecko", "Giant Radscorpion", "Cazador", "Mole Rat", "Giant Rat", "Night Stalker"), "N") | {"Deathclaw": "LR", "Spore Carrier": "NBLR"}
# style: Power Attack % Chance, and the shares of normal, forward, back, left and right (CSTD) [fnvtool esm decode]
STYLE = {"Gecko": (25, 25, 25, 0, 0, 0), "Green Gecko": (50, 0, 0, 0, 0, 0), "Fire Gecko": (50, 20, 20, 10, 25, 25), "Deathclaw": (50, 0, 40, 0, 30, 30), "Giant Radscorpion": (50, 30, 70, 0, 0, 0),
         "Cazador": (25, 50, 50, 0, 0, 0), "Mole Rat": (25, 30, 40, 30, 0, 0), "Giant Rat": (25, 40, 60, 0, 0, 0), "Night Stalker": (25, 0, 0, 0, 50, 50), "Spore Carrier": (35, 20, 40, 0, 20, 20),
         "Liberty Prime": (0, 20, 20, 20, 20, 20), "Radroach": (25, 20, 20, 20, 20, 20), "Unaggressive": (0, 0, 0, 0, 0, 0)}


def rule(body, style):
    chance, *shares = STYLE[style]
    return chance + 5 if chance and any(s for d, s in zip("NFBLR", shares) if d in CLIPS[body]) else 0


def split(name):
    body, *rest = name.removesuffix(", pinned").split(", ")
    return body, rest[0].removesuffix(" style").title() if rest and rest[0].endswith("style") else body


def count(path):
    """Per case: the reach, then power attacks and attacks within it, and beyond it."""
    names, blows, *_ = load(path)
    for c, name in names.items():
        w = [(b["d"], bool(b["mask"] >> 22 & 1)) for b in blows.get(c, []) if b["mask"]]
        far = max((d for d, power in w if not power), default=0)
        near, off = [p for d, p in w if d <= far + 5], [d for d, p in w if d > far + 5]
        yield name, far, sum(near), len(near), off


if __name__ == "__main__":
    print(f"{'case':40}{'reach':>6}{'power attacks in reach':>24}{'rule':>7}   power attacks from beyond it")
    n = [0, 0]
    for path in sys.argv[1:]:
        for name, far, p, total, off in count(path):
            body, style = split(name)
            if body not in CLIPS or style not in STYLE or not total:
                continue
            r = rule(body, style)
            n[0 if r else 1] += p
            print(f"{name:40}{far:6.0f}{p:12} of {total:3} ({p / total:4.0%}){r:6} %   " + (f"{len(off)}, {min(off):.0f} to {max(off):.0f} units" if off else "none"))
    print(f"where the rule says never: {n[1]} power attacks")
