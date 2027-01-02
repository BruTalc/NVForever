"""The same talk in NVForever and in the original, from the same spot: how large the original shows the speaker, and where their head bone lands.

    python match.py OURS ORIGINAL NAME=FROM_TOP:VIEW...     e.g. victor400=0.47:109

OURS and ORIGINAL are folders with NAME-talk1.png and NAME-talk2.png. FROM_TOP and VIEW are what NVForever's line `dialogue zoom:
in on ...` says for that run: where it puts the head bone, and how tall its view is there. The picture's features around the bone
are matched (SIFT) and a shift, a turn and a change of size fitted, outliers left out. Text that stays in its place is left out too."""
import sys, glob, cv2, numpy as np

def match(ours, theirs, from_top, view):
    a, b = cv2.imread(ours, 0), cv2.imread(theirs, 0); h, w = a.shape; c = from_top * h
    mask = np.zeros_like(a); cv2.circle(mask, (w // 2, int(c)), int((45 if view > 60 else 20) / view * h), 255, -1); mask[int(.8 * h):] = 0
    s = cv2.SIFT_create(8000, contrastThreshold=.01); ka, da = s.detectAndCompute(a, mask); kb, db = s.detectAndCompute(b, None)
    g = [m[0] for m in cv2.BFMatcher().knnMatch(da, db, k=2) if len(m) == 2 and m[0].distance < .8 * m[1].distance]
    P, Q = (np.float32([k[getattr(x, i)].pt for x in g]).reshape(-1, 2) for k, i in ((ka, 'queryIdx'), (kb, 'trainIdx')))
    moved = np.hypot(*(P - Q).T) > 2; P, Q = P[moved], Q[moved]
    if len(P) < 6: return None
    cv2.setRNGSeed(1); A, used = cv2.estimateAffinePartial2D(P, Q, ransacReprojThreshold=5, maxIters=20000)
    if A is None or used.sum() < 15: return None      # a few agreeing points are chance
    x, y = A @ [w / 2, c, 1]; return view / np.hypot(A[0, 0], A[1, 0]), x / w, y / h, int(used.sum())
def main(ours, theirs, *runs):
    for name, v in (r.split('=') for r in runs):
        f, view = map(float, v.split(':')); got = []
        for i in '12':
            for j in '12':
                one, two = (glob.glob(f'{d}/**/{name}-talk{n}.png', recursive=True) for d, n in ((ours, i), (theirs, j)))
                r = match(one[0], two[0], f, view) if one and two else None
                if r: got.append(r)
        if not got: print(f'{name:12} no match'); continue
        g = np.array(got); print(f'{name:12} {len(g)} pairs: view {g[:, 0].min():.1f} to {g[:, 0].max():.1f} units tall; head bone {g[:, 2].min():.3f} to {g[:, 2].max():.3f} from the top; {int(g[:, 3].min())} or more points')
if __name__ == '__main__': main(*sys.argv[1:])
