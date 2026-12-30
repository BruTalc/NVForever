"""How much of the picture the blood covers, in the pictures taken at the PIC lines of a hurtblood log.

Usage: python measure.py FOLDER [LEFT TOP RIGHT BOTTOM]
FOLDER holds frames.csv (picture name, frame ms, line ms, log line) and the pictures beside it. Each case's picture before the hit is the clean one.
The four numbers cut the window's frame off (pixels), default 12 50 12 12.
Per picture: dark = mean over the screen of 1 - brightness / clean brightness; covered = share of the screen darker by more than 8 %;
spots = separate covered patches above 0.1 % of the screen; color = mean change of red, green and blue where covered.
"""
import csv
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def load(p, cut):
    a = np.asarray(Image.open(p).convert("RGB"), dtype=float)
    return a[cut[1]:a.shape[0] - cut[3], cut[0]:a.shape[1] - cut[2]]


def spots(mask):
    """Separate patches on a grid of 4x4 pixel blocks, largest first, as shares of the screen."""
    h, w = (n // 4 for n in mask.shape)
    grid = mask[:h * 4, :w * 4].reshape(h, 4, w, 4).mean((1, 3)) > 0.5
    left, out = {tuple(x) for x in np.argwhere(grid)}, []
    while left:
        todo, n = [left.pop()], 0
        while todo:
            y, x = todo.pop()
            n += 1
            for q in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if q in left:
                    left.remove(q)
                    todo.append(q)
        out.append(n / (h * w))
    return sorted((x for x in out if x > 0.001), reverse=True)


def compare(clean, now):
    a, b = clean.mean(2) + 1, now.mean(2) + 1
    dark = 1 - b / a
    mask = dark > 0.08
    color = (now - clean)[mask].mean(0) if mask.any() else np.zeros(3)
    return dark.mean(), mask.mean(), spots(mask), color


def main(folder, *cut):
    cut = [int(x) for x in cut] or [12, 50, 12, 12]
    clean, seen = {}, set()
    print("case picture since_hit health | dark covered spots color")
    for r in csv.DictReader(open(Path(folder) / "frames.csv")):
        _, _, b, k, since, health, _ = r["line"].split("|")
        # Of the frames kept around a line, the last one: the line is written before its frame is drawn.
        rows = r["name"].rsplit("_", 1)[0]
        last = sorted(Path(folder).glob(rows + "_*.*"))[-1]
        if last.name != r["name"] or (b, k) in seen:
            continue
        seen.add((b, k))
        img = load(last, cut)
        if k == "-1":
            clean[b] = img
        elif b in clean and clean[b].shape == img.shape:
            dark, share, spot, color = compare(clean[b], img)
            print(f"{b:>3} {k:>3} {float(since):7.3f} {health:>6} | {dark:6.3f} {share:6.3f} {len(spot):3d} " + " ".join(f"{x:+5.0f}" for x in color))
        else:
            print(f"{b:>3} {k:>3} no clean picture of the same size")


if __name__ == "__main__":
    main(*sys.argv[1:])
