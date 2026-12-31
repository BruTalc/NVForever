"""The rule on new fights: job fresh, whose numbers were expected (predict) before it ran.
The rule: from the "a:" key (a power attack: from its swing's end) the first moment the player is in reach, with the style's plain attack
chance; else, and after a power attack that ends in reach, one Hold Timer later. In the open only gaps in which the player moved 20 units or
more count; at the fence all do.
Usage: python fresh.py predict SWAP_LOG REST_LOG      python fresh.py compare SWAP_LOG REST_LOG FRESH_LOG [...]     (more logs: builds of NVForever)
       python fresh.py check LOG     whether the scripts worked in job freshtrial or fresh"""
import math, random, statistics as st, sys
from fights import load
from powers import split
from replay import BODY, REACH, STYLE
from rule import gaps as held
from sixty import rates
OPEN = ["Gecko", "Green Gecko", "Deathclaw", "Giant Radscorpion", "Mole Rat", "Giant Rat", "Cazador", "Night Stalker", "Fire Gecko", "Giant Rat, radroach style", "Night Stalker, gecko style"]
FENCE = ["Green Gecko, fence", "Deathclaw, fence", "Night Stalker, fence"]


def fights(path, fence=False):
    """name -> [(gap, power, moments (seconds since the attack, distance), player moved)]"""
    names, blows, _, places, stops = load(path)
    out = {}
    for c, name in names.items():
        w = blows.get(c, [])
        for a, b in zip(w, w[1:]):
            way = [p for p in places.get(c, []) if a["g"] <= p[0] <= b["g"]]
            if len(way) > 1 and not any(a["t"] <= m <= b["t"] for m in stops):
                out.setdefault(name, []).append((b["g"] - a["g"], bool(a["mask"] and a["mask"] >> 22 & 1), [(p[0] - a["g"], math.dist(p[1:3], p[3:5])) for p in way], math.dist(way[0][3:5], way[-1][3:5]) >= 20))
    return out


def model(body, style, rows, n=400):
    """The rule's gaps where the player was, in these fights."""
    (clips, powers, _, settle), (chance, lo, hi), r, out = BODY[body], STYLE[style], random.Random(1), []
    for gap, power, way, _ in rows:
        key, end = (max(powers), max(powers)) if power else min(clips)
        back = next((t for t, d in way if t >= key - .02 and d <= REACH[body] + 2), gap)
        for _ in range(n):
            t = back + (max(r.uniform(lo, hi), .1) if (power and back < end + .05) or r.random() * 100 >= chance else 0)
            out.append(t if t < end else max(t, end + settle))
    return out


def predict(old):
    out = {}
    for name in OPEN:
        body, style = split(name)
        rows = [x for x in old[body] if x[3]]
        out[name] = st.mean(model(body, style, rows)), None
    for name in FENCE:
        body = name.split(",")[0]
        out[name] = st.mean(held(body, body, plain=True)), STYLE[body][0]
    return out


def check(path):
    """[(what, whether it is so)]: the scripts did what they should, whatever the creatures' pace."""
    lines = [line.strip().split("|") for line in open(path, encoding="latin-1")]
    of = lambda kind: [x for x in lines if x[0] == kind]
    fps, out = rates(path), [("the job ended by itself", bool(of("DONE"))), ("no FAIL line", not of("FAIL")), ("every CHECK line is good", all(x[3] == "1" for x in of("CHECK"))),
                             ("a CASE and an END line for every CHECK line", 0 < len(of("CHECK")) == len(of("CASE")) == len(of("END")))]
    for x in of("CASE"):
        c, name = x[2], x[3]
        blows, resets = [y for y in of("BLOW") if y[2] == c], [y for y in of("RESET") if y[2] == c]
        out.append((f"{name}: at least 10 attacks ({len(blows)})", len(blows) >= 10))
        if len(blows) > 1:
            clock = (float(blows[-1][7]) - float(blows[0][7])) / (float(blows[-1][1]) - float(blows[0][1]))
            rate = fps.get(name) or [0]
            out.append((f"{name}: 55 to 65 frames a second ({st.mean(rate):.0f}), game clock within 5 % of real time ({clock:.2f})", 55 <= st.mean(rate) <= 65 and abs(clock - 1) < .05))
        if name.endswith("fence"):
            off = [y for y in blows if math.dist((float(y[5]), float(y[6])), (34576, -120587)) > 60]
            out.append((f"{name}: the player is within 60 units of the fence spot at two thirds of the attacks or more ({len(blows) - len(off)} of {len(blows)})", 3 * len(off) <= len(blows)))
        else:
            far = [y for y in blows if math.dist((float(y[5]), float(y[6])), (37000, -117160)) > 1000]
            out.append((f"{name}: put back after every attack that found the player over 1000 units off ({len(far)}, put back {len(resets)} times)", all(any(0 <= float(z[1]) - float(y[1]) < .1 for z in resets) for y in far)))
    return out


def followed(rows, body, fixed=False):
    """Left and right attacks with the player in reach at the key, and those followed there. As written before job fresh ran, it needs a position between the key and the next
    attack; one comes only every 0.08 s, so it misses most attacks that go on at the key itself. fixed: takes the last position before the next attack then."""
    key = min(BODY[body][0])[0]
    near = [g for g, power, way, _ in rows if not power and next((d for t, d in way if t >= key - .02), way[-1][1] if fixed else 1e9) <= REACH[body] + 2]
    return sum(g <= key + .2 for g in near), len(near)


if __name__ == "__main__":
    if sys.argv[1] == "check":
        found = check(sys.argv[2])
        print("\n".join(("ok    " if ok else "FAULT ") + what for what, ok in found))
        sys.exit(not all(ok for _, ok in found))
    old = {}
    for path in sys.argv[2:4]:
        old |= fights(path)
    want = predict(old)
    if sys.argv[1] == "predict":
        for name, (gap, share) in want.items():
            print(f"{name:30} mean gap {gap:.2f} s" + (f", {share} % of left and right attacks followed at the key" if share else ""))
    else:
        for path in sys.argv[4:]:
            print("==", path.split("/")[-1])
            new, err, hit, near, hoped, right = fights(path), [], 0, 0, 0, [0, 0, 0]
            for name, (gap, share) in want.items():
                rows = [x for x in new.get(name, []) if share or x[3]]
                if len(rows) < 5:
                    print(f"{name:30} only {len(rows)} gaps")
                    continue
                g = [x[0] for x in rows]
                err.append(st.mean(g) - gap)
                line = f"{name:30} {st.mean(g):.2f} +- {st.stdev(g) / len(g) ** .5:.2f} s ({len(g)}), expected {gap:.2f} ({err[-1]:+.2f}){'' if abs(err[-1]) <= .35 else ' MISS'}"
                if share:
                    h, n = followed(rows, name.split(",")[0])
                    hit, near, hoped = hit + h, near + n, hoped + n * share / 100
                    h2, n2 = followed(rows, name.split(",")[0], True)
                    right = [right[0] + h2, right[1] + n2, right[2] + n2 * share / 100]
                    line += f"; followed {h} of {n} as counted before the run, {h2} of {n2} ({100 * h2 / max(n2, 1):.0f} %) with the count mended, expected {share} %"
                print(line)
            if err:
                print(f"root mean square error {(sum(e * e for e in err) / len(err)) ** .5:.2f} s")
            if near:
                print(f"at the fence, as counted before the run: {100 * hit / near:.0f} % followed, expected {100 * hoped / near:.0f} %")
                print(f"with the count mended: {right[0]} of {right[1]} ({100 * right[0] / right[1]:.0f} %) followed, expected {100 * right[2] / right[1]:.0f} %")
