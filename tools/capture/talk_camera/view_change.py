"""How a picture's view differs from an earlier one's, both taken from one place: the field of view and the turn.

    python view_change.py BEFORE.png DURING.png [--hfov 75]   the second picture's field of view, the first's given
    python view_change.py --calibrate A.png B.png             one field of view for both (the player turned in between)
    python view_change.py --test PICTURE                      check on pictures made from PICTURE with known changes

The background's features (SIFT) are matched; a camera that only turns and changes its field of view maps them by
K2 R K1^-1, which is fitted with outliers left out. A camera that also moved fits badly: see "median error"."""
import sys, argparse, numpy as np, cv2
from scipy.optimize import least_squares

def K(vfov, w, h):
    f = h / 2 / np.tan(np.radians(vfov) / 2); return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1.0]])
def vertical(hfov, w, h): return np.degrees(2 * np.arctan(np.tan(np.radians(hfov) / 2) * h / w))
def project(H, p):
    q = np.c_[p, np.ones(len(p))] @ H.T; return q[:, :2] / q[:, 2:]
def mapping(vf1, vf2, yaw, pitch, w, h):
    # x right, y down, z ahead; yaw to the right and pitch up, degrees: the turn from the first view to the second
    y, p = np.radians([yaw, pitch])
    Ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    return K(vf2, w, h) @ (Ry @ Rx).T @ np.linalg.inv(K(vf1, w, h))
def matches(a, b):
    s = cv2.SIFT_create(8000, contrastThreshold=0.01); g = [cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in (a, b)]
    ka, da = s.detectAndCompute(g[0], None); kb, db = s.detectAndCompute(g[1], None)
    m = [x for x, y in (t for t in cv2.BFMatcher().knnMatch(da, db, k=2) if len(t) == 2) if x.distance < 0.75 * y.distance]
    P = np.array([ka[x.queryIdx].pt for x in m]); Q = np.array([kb[x.trainIdx].pt for x in m])
    # a text or pointer that stays at its place on the screen is not the background
    still = np.hypot(*(P - Q).T) < 0.5
    return (P, Q) if still.mean() > 0.9 else (P[~still], Q[~still])
def fit(a, b, vf1=None):
    h, w = a.shape[:2]; P, Q = matches(a, b)
    if len(P) < 12: return dict(error=f'only {len(P)} matches')
    H, keep = cv2.findHomography(P, Q, cv2.USAC_MAGSAC, 3.0, maxIters=20000, confidence=0.9999)
    if H is None: return dict(error='no mapping found')
    k = keep.ravel() > 0; P, Q = P[k], Q[k]
    full = (lambda x: (x[0], x[0], x[1], x[2])) if vf1 is None else (lambda x: (vf1, *x))
    f = lambda x: (project(mapping(*full(x), w, h), P) - Q).ravel()
    best = min((least_squares(f, s, loss='soft_l1', x_scale=[1, 1, 1]) for s in ([20, 0, 0], [40, 0, 0], [60, 0, 0], [50, 15, 0], [50, -15, 0])), key=lambda r: r.cost)
    v1, v2, yaw, pitch = full(best.x); e = np.hypot(*f(best.x).reshape(-1, 2).T)
    return dict(vfov=v2, yaw=yaw, pitch=pitch, magnified=np.tan(np.radians(v1) / 2) / np.tan(np.radians(v2) / 2), used=len(P), median_error=np.median(e))
def say(name, r): print(name, ' '.join(f'{k}={v:.2f}' if isinstance(v, float) else f'{k}={v}' for k, v in r.items()))
def test(path):
    # The picture is taken as a wide view; both test views are cut out of it, so nothing beyond it is needed.
    im = cv2.imread(path); h, w = im.shape[:2]; wide, bad = 75.0, 0
    for v2, yaw, pitch, blur in ((59.8, 0, 0, 0), (59.8, 6, -3, 0), (45, 4, -4, 0), (35, 5, -5, 1.5), (29.5, 6, -6, 2), (29.5, 6, -6, 4)):
        one = cv2.warpPerspective(im, mapping(wide, 59.8, 0, 0, w, h), (w, h), flags=cv2.INTER_CUBIC)
        two = cv2.warpPerspective(im, mapping(wide, v2, yaw, pitch, w, h), (w, h), flags=cv2.INTER_CUBIC)
        if blur: two = cv2.GaussianBlur(two, (0, 0), blur)
        if v2 == 59.8 and not yaw: two = np.clip(two * 0.9 + 3, 0, 255).astype('uint8')
        for z in (one, two): cv2.putText(z, 'a caption that stays', (60, h - 60), 0, 1, (80, 200, 255), 2)
        r = fit(one, two, 59.8); ok = 'vfov' in r and abs(r['vfov'] - v2) < 0.6 and abs(r['yaw'] - yaw) < 0.5 and abs(r['pitch'] - pitch) < 0.5; bad += not ok
        say(f"{'ok  ' if ok else 'FAIL'} made with vfov={v2} yaw={yaw} pitch={pitch} blur={blur}: found", r)
    r = fit(*[cv2.warpPerspective(im, mapping(wide, 50, y, 0, w, h), (w, h)) for y in (-6, 6)]); ok = 'vfov' in r and abs(r['vfov'] - 50) < 1; bad += not ok
    say(f"{'ok  ' if ok else 'FAIL'} calibration, made with vfov=50 yaw=12: found", r); return bad
if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('files', nargs='+'); a.add_argument('--hfov', type=float, default=75); a.add_argument('--calibrate', action='store_true'); a.add_argument('--test', action='store_true'); a = a.parse_args()
    if a.test: sys.exit(test(a.files[0]))
    A, B = map(cv2.imread, a.files); h, w = A.shape[:2]
    say(a.files[1], fit(A, B, None if a.calibrate else vertical(a.hfov, w, h)))
