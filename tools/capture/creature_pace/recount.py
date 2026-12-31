"""The counts of stuck.py and chain.py made a second time, written from the log's format alone (make_scripts.py's list of lines) and sharing no code with them, to check them.
What differs on purpose: each clip has its own key (seconds from the clip's start to its "a:" text key); where the two stood at the key is drawn between the positions before and
after it, whether or not the next blow has begun; "in reach" is the farthest any left or right attack of that body began in the logs given; "went on" is within 0.1 s of the key.
Usage: python recount.py [--list] LOG [...]     (--list: one line per blow)"""
import bisect, collections, sys
KEYS = {"Gecko": (.53, .53), "Green Gecko": (.53, .53), "Fire Gecko": (.53, .53), "Deathclaw": (.97, .97), "Giant Radscorpion": (1.27, 1.30), "Cazador": (.87, 1.), "Mole Rat": (.8, .8),
        "Giant Rat": (.83, .93), "Night Stalker": (1.41, 1.37), "Spore Carrier": (.97, .97)}


def read(path):
    """One dictionary per left or right attack that another attack follows."""
    name, blows, spots, breaks, jumps = {}, collections.defaultdict(list), collections.defaultdict(list), [], set()
    for number, line in enumerate(open(path, encoding="latin-1"), 1):
        f = line.strip().split("|")
        if f[0] == "CASE":
            name[f[2]] = f[3]
        elif f[0] == "BLOW":
            blows[f[2]].append(dict(line=number, real=float(f[1]), start=float(f[7]), far=float(f[4]), clip=0))
        elif f[0] == "CLIP" and blows[f[2]]:
            blows[f[2]][-1]["clip"] = int(float(f[3]))
        elif f[0] == "POS":
            spots[f[2]].append((float(f[7]), *map(float, f[3:7])))
        elif f[0] in ("MSG", "AGAIN", "RESET"):
            breaks.append(float(f[1]))
            if f[0] == "RESET":
                jumps.add((f[2], len(spots[f[2]])))   # the player was put back before this position: nothing is drawn across it
    for case, seq in blows.items():
        body = name[case].split(",")[0]
        if body not in KEYS:
            continue
        times = [s[0] for s in spots[case]]

        def where(t):
            i = bisect.bisect_right(times, t)
            if i in (0, len(times)):
                return None
            a, b = spots[case][i - 1:i + 1]
            k = (t - a[0]) / (b[0] - a[0]) if b[0] > a[0] and (case, i) not in jumps else 0
            return [u + k * (v - u) for u, v in zip(a[1:], b[1:])]
        for this, following in zip(seq, seq[1:]):
            if this["clip"] not in (1, 2) or any(this["real"] <= b <= following["real"] for b in breaks):
                continue
            key = KEYS[body][this["clip"] - 1]
            first, last, then = where(this["start"]), where(following["start"]), where(this["start"] + key)
            yield dict(log=path.split("/")[-1], line=this["line"], next=following["line"], name=name[case], body=body, began=this["far"], key=key, gap=following["start"] - this["start"],
                       held=name[case].endswith("pinned"), fence=name[case].endswith("fence"),
                       apart=None if then is None else ((then[0] - then[2]) ** 2 + (then[1] - then[3]) ** 2) ** .5,
                       moved=None if None in (first, last) else ((first[2] - last[2]) ** 2 + (first[3] - last[3]) ** 2) ** .5)


if __name__ == "__main__":
    rows = [r for path in sys.argv[1:] if path != "--list" for r in read(path)]
    reach = collections.defaultdict(float)
    for r in rows:
        reach[r["body"]] = max(reach[r["body"]], r["began"])
    print("reach:", ", ".join(f"{b} {d:.0f}" for b, d in reach.items()))
    total = collections.defaultdict(lambda: [0, 0, 0])
    for r in rows:
        if r["apart"] is None or r["moved"] is None:
            total["left out, no position"][0] += 1
            continue
        near, on = r["apart"] <= reach[r["body"]] + 2, r["gap"] <= r["key"] + .1
        row = "at the fence" if r["fence"] else "put back every frame" if r["held"] else "free, moved 20 units or more" if r["moved"] >= 20 else "free, moved less"
        for g in (row, *((f"   {row}: {r['name']}",) if row != "free, moved 20 units or more" or near else ())):
            total[g][0] += 1
            total[g][1] += near
            total[g][2] += near and on
        if "--list" in sys.argv:
            print(f"{r['log']}:{r['line']}-{r['next']} {r['name']}: gap {r['gap']:.3f}, key {r['key']}, apart {r['apart']:.0f} of {reach[r['body']]:.0f}, moved {r['moved']:.0f}: {row}, {'in' if near else 'out of'} reach, {'went on' if on else 'did not'}")
    for g, (n, near, on) in sorted(total.items(), key=lambda x: (x[0].strip().split(":")[0], x[0][0] == " ", x[0])):
        print(f"{g:60} {n:3} blows, in reach at the key {near:3}, went on {on:3}" + (f" ({100 * on / near:.0f} %)" if near else ""))
