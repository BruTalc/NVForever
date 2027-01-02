"""How tall the original's view is where a speaker stands, from the angles view_change.py printed.

    python heights.py VIEWS.txt SPEAKERS.json RUNS.jsonl...

VIEWS.txt: lines of view_change.py, each with the run's name in front. RUNS.jsonl: what cam.py wrote. SPEAKERS.json is private,
since it holds the game's own numbers: the first word of a run's name up to its distance, for example
{"victor": ["skeleton.json", SCALE]}, the skeleton as `fnvtool nif decode --json` prints it and the scale of the placed speaker.

The view is 2 d tan(v / 2) tall at distance d: here from the eye to `Bip01 Head` in the skeleton's rest pose. An animation may
hold the head elsewhere (Marcus and Lily lean forward), so a speaker with pictures from two or more distances also gets a fit that
leaves open how far the head is from there, and match.py measures the same height another way."""
import sys, json, re, numpy as np
from scipy.optimize import least_squares

def head(path, cache={}):
    """Bip01 Head in the skeleton's rest pose: how far to the front, in game units."""
    if path not in cache:
        B = json.load(open(path))['blocks']; up = {c: b['index'] for b in B for c in b['fields'].get('children', []) if c >= 0}
        i = next(b['index'] for b in B if b['fields'].get('name') == 'Bip01 Head'); at = np.zeros(3)
        while i is not None:
            f = B[i]['fields']; at = np.array(f['rotation'], float).reshape(3, 3) @ at * f.get('scale', 1) + np.array(f['translation'], float); i = up.get(i)
        cache[path] = at
    return cache[path]
def height(vfov, pitch, distance): return 2 * distance / np.cos(np.radians(pitch)) * np.tan(np.radians(vfov) / 2)
def main(views, speakers, *runs):
    S = json.load(open(speakers)); R = {r['name']: r for f in runs for r in map(json.loads, open(f))}; seen = []; far = {}
    for line in open(views):
        name, *rest = line.split(); v = {k: float(x) for k, x in (p.split('=') for p in rest)}; r = R[name.split(':')[0]]
        who = re.match('[a-z]+', name)[0]; path, scale = S[who]; o = dict(x.split('=') for x in r['options'] if '=' in x)
        front = head(path)[1] * scale * float(o.get('scale', 1)) * np.cos(np.radians(float(o.get('turn', 0)) + float(o.get('front', 0))))
        if v['magnified'] < 1.01: print(f'{name:20} {r["asked"]:4.0f} units  {v["vfov"]:6.2f} deg  the view does not narrow'); continue
        if not any('=' in x for x in r['options'] if x[:5] != 'front') and '-' not in name: far.setdefault(who, []).append((r['asked'] - front, v['vfov'], v['pitch']))
        h = height(v['vfov'], v['pitch'], r['asked'] - front); seen.append(h); print(f'{name:20} {r["asked"]:4.0f} units  {v["vfov"]:6.2f} deg  {h:6.1f} units tall')
    print(f'{len(seen)} views, {min(seen):.1f} to {max(seen):.1f} units tall, middle {np.median(seen):.1f}')
    for who, a in far.items():
        if len({x[0] for x in a}) < 2: continue
        d, v, p = np.array(a).T; x = least_squares(lambda x: height(v, p, d + x[1]) / x[0] - 1, [130, 0], x_scale=[1, .1]).x; off = height(v, p, d + x[1]) / x[0] - 1
        print(f'{who:20} {len(a)} views, fitted  {x[0]:6.1f} units tall, the head {x[1]:+.1f} units further than in the rest pose, largest miss {100 * abs(off).max():.1f} %')
if __name__ == '__main__': main(*sys.argv[1:])
