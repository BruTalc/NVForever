"""The pace NVForever gives a creature whose target stays within reach (docs/design/combat-ai.md §15.2), beside what was measured.
At the clip's "a:" key it attacks with its style's chance. If it doesn't, or after a power attack, it waits one Hold Timer (from the key, or the power
attack's end), then attacks without a roll; an attack chance of 0 is never. No blow begins between the clip's end and the end of the swing.
--again also prints the same rule with a new roll after every hold, and with the plain attack
chance, without the hand-to-hand bonus and the skill modifier. Usage: python rule.py [--again] LOG [...]     (jobs pin and chance)"""
import random, statistics as st, sys
from fights import load
# body: ordinary clips (key, end), power clips (end), combat skill, seconds of swing after a power attack's clip [Fallout - Meshes.bsa, FalloutNV.esm]
GECKO = ([(.53, 1.)], [1.5, 1.7])
BODY = {"Gecko": (*GECKO, 40, .2), "Green Gecko": (*GECKO, 100, .2), "Deathclaw": ([(.97, 1.)], [1.5, 1.333, 1.333], 85, .2),
        "Giant Radscorpion": ([(1.27, 1.5), (1.3, 1.5)], [1.267, 1.267, 1.667], 65, .2), "Cazador": ([(.87, 1.167), (1., 1.2)], [1.7, 1.833], 80, .2),
        "Mole Rat": ([(.8, 1.)], [1.], 40, .12), "Giant Rat": ([(.83, 1.), (.93, 1.)], [1.], 40, .12), "Night Stalker": ([(1.41, 1.567), (1.37, 1.467)], [2.], 65, .2),
        "Spore Carrier": ([(.97, 1.)], [1.], 80, .2)}
# style: attack chance, power attack chance, Hold Timer (CSTY)
STYLE = {"Gecko": (60, 25, .1, .35), "Green Gecko": (70, 0, .5, 1.5), "Deathclaw": (100, 50, .2, .4), "Giant Radscorpion": (70, 50, .5, 1.5), "Cazador": (90, 25, .1, .7),
         "Mole Rat": (40, 25, .5, 2.), "Giant Rat": (40, 25, .5, 2.), "Night Stalker": (40, 25, .5, 1.5), "Spore Carrier": (100, 35, 0, 0),
         "Unaggressive": (0, 0, .5, 1.5), "Liberty Prime": (50, 0, .5, 1.5), "Radroach": (70, 25, 1.5, 3.)}


def gaps(body, style, again=False, plain=False, n=20000):
    (clips, powers, skill, settle), (attack, power, lo, hi) = BODY[body], STYLE[style]
    if attack == 0:
        return []
    r, out, p = random.Random(1), [], attack + (0 if plain else 5 + 20 * skill / 100)   # with the hand-to-hand bonus and the skill modifier
    for _ in range(n):
        rolls = True
        if r.random() * 100 < power:
            end = t = r.choice(powers)
            t += max(r.uniform(lo, hi), .1)
            rolls = again
        else:
            t, end = r.choice(clips)
        while rolls and r.random() * 100 >= p:
            t += max(r.uniform(lo, hi), .1)
            rolls = again
        out.append(t if t < end else max(t, end + settle))
    return out


if __name__ == "__main__":
    again = "--again" in sys.argv
    print(f"{'body, style':34}{'gaps':>5}{'measured mean':>16}{'median':>8}{'rule mean':>12}{'median':>8}" + (f"{'a roll after every hold':>26}{'plain chance':>14}" if again else ""))
    err, err2, err3 = [], [], []
    for path in (x for x in sys.argv[1:] if x[0] != "-"):
        names, blows, _, _, stops = load(path)
        for c, name in names.items():
            body, *rest = name.removesuffix(", pinned").split(", ")
            style = rest[0].removesuffix(" style").title() if rest else body
            if not name.endswith("pinned"):
                continue
            w = blows.get(c, [])
            m = [b["g"] - a["g"] for a, b in zip(w, w[1:]) if not any(a["t"] <= x <= b["t"] for x in stops)]
            q = gaps(body, style)
            line = f"{body + ', ' + style:34}{len(m):5}" + (f"{st.mean(m):16.2f}{st.median(m):8.2f}" if m else f"{'no blow':>16}{'':8}") + (f"{st.mean(q):12.2f}{st.median(q):8.2f}" if q else f"{'no blow':>12}")
            if m and q:
                err.append(st.mean(q) - st.mean(m))
                if again:
                    a2, a3 = st.mean(gaps(body, style, True)), st.mean(gaps(body, style, plain=True))
                    err2.append(a2 - st.mean(m))
                    err3.append(a3 - st.mean(m))
                    line += f"{a2:26.2f}{a3:14.2f}"
            print(line)
    rms = lambda x: (sum(e * e for e in x) / len(x)) ** .5
    print(f"{len(err)} cases, root mean square error of the mean gap {rms(err):.2f} s" + (f"; with a roll after every hold {rms(err2):.2f} s, with the plain chance {rms(err3):.2f} s" if again else ""))
