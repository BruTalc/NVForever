#!/usr/bin/env python3
"""NVForever's pictures before and after the lamps' highlight, beside the original's.

python compare_build.py <folder with all the pictures>     (numpy and Pillow; under a minute)

Ours are laid over the original's by matching tiles (the field of view differs by about 1%) and
blurred over 11 pixels at 1280x720, so that the last half pixel does not count. Levels are display values,
0 to 255, the mean of red, green and blue. "Untouched" is where our before and after differ by
less than 0.6: the highlight plays no part there, so it shows how bright the original's whole
picture is beside ours. That factor is measured without the highlight, and never from it."""
import os
import sys

import numpy as np
from PIL import Image

from shine import blur, nudge

EDGE = np.s_[20:700, 20:1260]


def load(folder, name):
    return np.asarray(Image.open(os.path.join(folder, name + ".png")).convert("RGB").resize((1280, 720), Image.BOX)).astype(float)


def lay_over(ours, original):
    """The map from the original's pixels to ours (shift, scale, shear), and how well it fits."""
    fine = lambda a: (lambda g: g - blur(g, 8))(np.log(a.mean(2) + 4))
    a, b, found = fine(original), fine(ours), []
    for y in range(0, 720 - 88, 48):
        for x in range(0, 1280 - 104, 64):
            box = np.s_[y:y + 88, x:x + 104]
            if a[box][16:-16, 16:-16].std() < .03:
                continue
            r = nudge(a[box], b[box], 16)
            if r and r[2] > .55:
                found.append((x + 52, y + 44, x + 52 + r[1], y + 44 + r[0]))
    p = np.array(found)
    at, good = np.c_[np.ones(len(p)), p[:, :2]], np.ones(len(p), bool)
    for _ in range(5):
        m = np.linalg.lstsq(at[good], p[good, 2:], rcond=None)[0]
        off = np.linalg.norm(at @ m - p[:, 2:], axis=1)
        good = off < max(3 * np.median(off), .3)
    return m, f"laid over by {good.sum()} of {len(p)} tiles, median {np.median(off):.2f} pixels off"


def moved(a, m):
    yy, xx = np.mgrid[0:720, 0:1280]
    x, y = (np.clip(m[0, i] + m[1, i] * xx + m[2, i] * yy, 0, end) for i, end in ((0, 1278.99), (1, 718.99)))
    i, j = y.astype(int), x.astype(int)
    p, q = (x - j)[..., None], (y - i)[..., None]
    return (a[i, j] * (1 - p) + a[i, j + 1] * p) * (1 - q) + (a[i + 1, j] * (1 - p) + a[i + 1, j + 1] * p) * q


soft = lambda a: blur(a.mean(2), 5)[EDGE]


def view(folder, name, original, label):
    o, b, a = (load(folder, n) for n in (original, f"before-{name}", f"after-{name}"))
    m, how = lay_over(b, o)
    o, b, a = soft(o), soft(moved(b, m)), soft(moved(a, m))
    still, shiny = (abs(a - b) < .6) & (b > 12) & (o > 6) & (b < 200), a - b > 4
    level = np.median(o[still] / b[still])
    quarter = np.percentile(o[still] / b[still], (25, 75))
    print(f"\n{name}, {label}: {how}")
    print(f"  untouched things, {still.mean():.0%} of the picture: the original is {level:.2f} times ours (middle half {quarter[0]:.2f} to {quarter[1]:.2f})")
    print(f"  where the highlight adds more than 4, {shiny.mean():.0%} of the picture: original {o[shiny].mean():.1f}, before {b[shiny].mean():.1f}, after {a[shiny].mean():.1f}")
    for what, v in (("before", b), ("after", a)):
        print(f"  {what:7} off by {abs(v - o).mean():5.1f} on average; {abs(v * level - o).mean():5.1f} with ours at the original's level ({(v[shiny] * level - o[shiny]).mean():+.1f} on the shiny part)")


def alone(folder):
    """The pump station at glossiness 10 minus 2000, with the test plugins."""
    o10, o0 = load(folder, "R5-G10"), load(folder, "R5-G2000")
    ours = {n: load(folder, f"{n}-pump-G{g}") for n, g in (("before", 10), ("after", 10))}
    plain = {n: load(folder, f"{n}-pump-G2000") for n in ours}
    m, how = lay_over(plain["after"], o0)
    o10, o0 = soft(o10), soft(o0)
    added = {n: soft(moved(ours[n], m)) - soft(moved(plain[n], m)) for n in ours}
    still = (abs(added["after"]) < .6) & (o0 > 6)
    level = np.median(o10[still] / o0[still])
    print(f"\npump, the highlight alone (glossiness 10 minus 2000): {how}")
    print(f"  untouched things: the original's picture at 10 is {level:.3f} times as bright as the one at 2000, so it is undone first")
    for what, o in (("as they are", o10 - o0), ("that undone", o10 / level - o0)):
        for n, v in added.items():
            print(f"  {what}: {n:7} correlation {np.corrcoef(v.ravel(), o.ravel())[0, 1]:.2f}, ours is {(v * o).sum() / (o * o).sum():.2f} times the original's, mean {v.mean():.1f} and {o.mean():.1f}")


if __name__ == "__main__":
    where = sys.argv[1]
    for place in ("stairs", "storage", "khan", "pump"):
        view(where, place, f"orig-{place}", "nothing altered")
    view(where, "stairs", "W8-S0", "the original without its bloom (test plugin)")
    alone(where)
