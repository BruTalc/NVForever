"""Count the blood spots, and how dark they are, in the pictures taken at the PIC lines of a hurtblood log.

Usage: python measure.py FOLDER [LEFT TOP RIGHT BOTTOM]
FOLDER holds frames.csv (picture name, frame ms, line ms, log line) and the pictures beside it (BMP, PNG or JPG). Each case is compared with its own last picture before the hit.
The four numbers cut the window's frame off (pixels), default 2 34 2 4.
Per picture: spots = separate dark centers; dark = mean over the screen of 1 - brightness / clean brightness, in percent. A spot half off the screen
counts when its center is on it or its edge is darkest at the border. Two spots closer than about a twentieth of the width count as one, so many spots are counted too low.
"""
import csv
import sys
from pathlib import Path

import numpy as np
from PIL import Image

FAINT = 0.07    # a center darkens the clean picture by at least this share
STANDS = 0.012  # and stands out from the ring around it by this


def load(p, cut):
    a = np.asarray(Image.open(p).convert("RGB"), dtype=float)
    return a[cut[1]:a.shape[0] - cut[3], cut[0]:a.shape[1] - cut[2]]


def shrink(a, n=8):
    h, w = a.shape[0] // n, a.shape[1] // n
    return a[:h * n, :w * n].reshape(h, n, w, n, 3).mean((1, 3, 4))


def darkness(clean, now):
    return 1 - (shrink(now) + 1) / (shrink(clean) + 1)


def centers(d, reach=3):
    """Cells darker than all within REACH cells, and than the mean of the ring just outside."""
    h, w = d.shape
    pad = np.pad(d, reach + 1, constant_values=np.nan)
    out = []
    for y in range(h):
        for x in range(w):
            v = d[y, x]
            if v < FAINT:
                continue
            box = pad[y + 1:y + 2 * reach + 2, x + 1:x + 2 * reach + 2]
            ring = pad[y:y + 2 * reach + 3, x:x + 2 * reach + 3].copy()
            ring[1:-1, 1:-1] = np.nan
            if v >= np.nanmax(box) and v - np.nanmean(ring) > STANDS:
                out.append((x, y, v))
    return out


def read(folder, cut):
    """{(case, picture): (log fields, picture)}; of the frames kept around a line, the last one, and of repeated lines the last."""
    lines = {}
    for r in csv.DictReader(open(Path(folder) / "frames.csv")):
        lines[r["name"].rsplit("_", 1)[0]] = r["line"].split("|")
    out = {}
    for name, f in sorted(lines.items()):
        files = sorted(p for p in Path(folder).glob(name + "_*") if p.suffix.lower() in (".bmp", ".png", ".jpg"))
        if files:
            out[int(f[2]), int(f[3])] = (f, files[-1])
    return {k: (f, load(p, cut)) for k, (f, p) in out.items()}


def main(folder, *cut):
    pics = read(folder, [int(x) for x in cut] or [2, 34, 2, 4])
    print("case picture seconds_since_hit health | spots dark% | game clock, s")
    for (b, k), (f, a) in sorted(pics.items()):
        if k < 0 or (b, -1) not in pics:
            continue
        d = darkness(pics[b, -1][1], a)
        print(f"{b:>3} {k:>3} {float(f[4]):7.3f} {f[5]:>6} | {len(centers(d)):3d} {100 * d.mean():6.2f} | {f[7] if len(f) > 7 else '-'}")


if __name__ == "__main__":
    main(*sys.argv[1:])
