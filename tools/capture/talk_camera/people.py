"""How tall the original's view is where a person stands, against the size of their head model.

    python people.py VIEWS.txt PEOPLE.json RUNS.jsonl...

VIEWS.txt and RUNS.jsonl as for heights.py. PEOPLE.json is private, since it holds the game's own numbers: the first word of a run's
name up to its distance, for example {"chet": ["head.json", "skeleton.json", SCALE]}: the head model of the person's race and sex and
their skeleton, both as `fnvtool nif decode --json` prints them, and the scale of the placed person times their own height (their
race's when they have none). A run's own model, such as one with a changed sphere, goes under the run's full name.

The head model's skin data stores a sphere per bone. They are placed on the skeleton at rest and merged into one; the view should be
RATIO times its radius tall. The script prints how far each view is from that, never the radius."""
import sys, json, re, numpy as np
RATIO = 4.29

def blocks(path): return json.load(open(path))['blocks']
def at_rest(B):
    """Each named bone's turn, scale and place in the skeleton at rest."""
    up = {c: b['index'] for b in B for c in b['fields'].get('children', []) if c >= 0}; out = {}
    def world(i):
        f = B[i]['fields']; R = np.array(f['rotation'], float).reshape(3, 3) * f.get('scale', 1); t = np.array(f['translation'], float)
        if i not in up: return np.eye(3), np.zeros(3)      # the root is placed by the game
        P, p = world(up[i]); return P @ R, P @ t + p
    for b in B:
        if 'rotation' in b['fields'] and b['fields'].get('name'): out.setdefault(b['fields']['name'], world(b['index']))
    return out
def merge(a, b):
    (c, r), (e, s) = a, b; d = np.linalg.norm(e - c)
    if d + s <= r: return a
    if d + r <= s: return b
    big = (d + r + s) / 2; return c + (e - c) * (big - r) / d, big
def head(model, skeleton, cache={}):
    """The merged sphere: center and radius, in the skeleton's units."""
    if (model, skeleton) not in cache:
        B, rest, all_ = blocks(model), at_rest(blocks(skeleton)), None
        skin = next(b['fields'] for b in B if 'SkinInstance' in b['type']); data = next(b['fields'] for b in B if b['type'] == 'NiSkinData')
        for bone, entry in zip(skin['bones'], data['bone_list']):
            R, t = rest[B[bone]['fields']['name']]; s = entry['bounding_sphere']; here = R @ np.array(s['center'], float) + t, s['radius']
            all_ = here if all_ is None else merge(all_, here)
        cache[model, skeleton] = all_
    return cache[model, skeleton]
def main(views, people, *runs):
    S = json.load(open(people)); R = {r['name']: r for f in runs for r in map(json.loads, open(f))}; off = {}
    for line in open(views):
        name, *rest = line.split(); v = {k: float(x) for k, x in (p.split('=') for p in rest)}; r = R[name.split(':')[0]]
        who = re.match('[a-z]+', name)[0]; model, skeleton, scale = S.get(name.split(':')[0], S[who])
        scale *= float(dict(x.split('=') for x in r['options'] if '=' in x).get('scale', 1)); center, radius = head(model, skeleton)
        d = r['asked'] / np.cos(np.radians(v['pitch'])); tall = 2 * d * np.tan(np.radians(v['vfov']) / 2); miss = 100 * (tall / (RATIO * radius * scale) - 1)
        off.setdefault(who, []).append(miss); print(f'{name:26} {r["asked"]:4.0f} units  {v["vfov"]:6.2f} deg  {tall:5.1f} units tall, {miss:+5.1f} % from the rule')
    print(f'{len(off)} people; {sum(abs(m) <= 2 for a in off.values() for m in a)} of {sum(map(len, off.values()))} views within 2 %')
if __name__ == '__main__': main(*sys.argv[1:])
