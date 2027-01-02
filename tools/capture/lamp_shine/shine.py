#!/usr/bin/env python3
"""Which formula gives the original's highlight of lamps on a shiny surface?

Draws a room from the game's own files, from the same eye as pictures of the original, and
compares eight formulas with what the highlight added there: a picture with the surface at
glossiness 2, 10 or 60 minus one at 2000, which leaves the plain light.

Everything but the scores is settled by the PLAIN picture: the camera, the brightness of the
plain light, and whether the pictures can be used at all. A picture that fails a check is
INVALID and gets no scores (add --anyway to look for the fault).

python shine.py <Data dir> <folder with the pictures> <view>     (numpy and Pillow; 4 GB)"""
import io
import os
import struct
import sys
import zlib
import numpy as np
from PIL import Image

W, H, GLOSSES, ANISO = 2560, 1440, (2, 10, 60), 8
LW = np.array([.299, .587, .114])
OFFICE = ("offrmcorin01.nif", "offrmcorin05.nif", "offrmcorinexsml01.nif", "offrmcorinexsmr01.nif")
NEO = dict(cell="HooverDamIntODeckStorage", meshes=("neormcorin01.nif", "neormalcove02.nif", "neormwallonlyleft01.nif"),
           wall="neoclassicalmaintile01_n.dds", radius={"TempLight01": 800}, shared=0x11C0C1)
POST = dict(cell="HDCombatTest", meshes=("dlcanchartsmmid01.nif", "dlcanchartsmwall01.nif"), wall="artilleryconcretebasequad03_n.dds", shared=0x11C0C1)
# eye, heading (degrees, clockwise from north), the models whose glossiness the pictures change, the
# compared shapes' normal map; hidden: the placed things the test
# plugin hides unless they are fixed furniture; radius: what the test plugin sets.
VIEWS = {
    "stairs": dict(plugins=["FalloutNV.esm", "LonesomeRoad.esm"], cell="NVDLC04DivideStartBldg", eye=(-60, 0, 480), heading=0, meshes=("offhallsmstairs02pit.nif",),
                   wall="offhallnwall01_n.dds", shared=0x0100A4EF, pictures={2: "W8-S5", 10: "W8-S0", 60: "W8-S2", 2000: "W8-S4"}),
    "storage-a": dict(NEO, eye=(5150, -21450, 33850), heading=270, pictures="R2-A-G"),
    "storage-b": dict(NEO, eye=(4870, -21560, 33850), heading=45, pictures="R2-B-G"),
    "checkpoint-a": dict(POST, eye=(4560, -21685, 33775), heading=270, pictures="R3-A-G"),
    "checkpoint-b": dict(POST, eye=(4415, -21820, 33775), heading=330, pictures="R3-B-G"),
    "khan": dict(cell="BCKhanHideout", eye=(2101, -214, 11420), heading=135, meshes=OFFICE, wall="offrmfloor01_n.dds", shared=0x11C0C1, hidden=(b"REFR",), pictures="R4-G"),
    "pump": dict(cell="1EWestPumpStation", eye=(2377, 563, 10148), heading=315, wall="offrmfloor01_n.dds", shared=0x11C0C1, hidden=(b"REFR", b"ACHR"), pictures="R5-G",
                 meshes=("offrmcorin01.nif", "offrmmid01.nif", "offrmwall01.nif", "offrmwallexsm01.nif")),
}
FIXED = (b"STAT", b"FURN", b"CONT", b"LIGH", b"DOOR")
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
wrong = []


def check(good, what):
    print(("ok       " if good else "INVALID  ") + what)
    if not good:
        wrong.append(what)


# --- The game's files -------------------------------------------------------------------

class Archives:
    def __init__(self, data):
        self.at = {}
        for a in sorted(os.listdir(data)):
            if a.lower().endswith(".bsa") and not any(w in a for w in ("Sound", "Voices", "Invalidation")):
                self.index(os.path.join(data, a))

    def index(self, path):
        with open(path, "rb") as f:
            _, _, _, flags, folders, _, _, names_len, _ = struct.unpack("<4s8I", f.read(36))
            counts = [struct.unpack("<QII", f.read(16))[1] for _ in range(folders)]
            files = []
            for n in counts:
                d = f.read(f.read(1)[0])[:-1].decode("latin1")
                files += [(d,) + struct.unpack("<QII", f.read(16))[1:] for _ in range(n)]
            names = f.read(names_len).split(b"\0")
        for (d, size, offset), name in zip(files, names):
            self.at.setdefault((d + "\\" + name.decode("latin1")).lower(), (path, flags, size, offset))

    def read(self, name):
        path, flags, size, offset = self.at[name.lower()]
        with open(path, "rb") as f:
            f.seek(offset)
            b = f.read(size & 0x3FFFFFFF)
        if flags & 0x100:
            b = b[1 + b[0]:]
        return zlib.decompress(b[4:]) if bool(flags & 4) != bool(size & 0x40000000) else b


def text(fields, name):
    return fields.get(name, b"").split(b"\0")[0].decode("latin1")


def records(data, plugins, cell_name):
    """One cell, what is placed in it, and every record something placed can name: (type, fields, flags, its cell)."""
    out, wanted = {}, set()
    for at, plugin in enumerate(plugins):
        with open(os.path.join(data, plugin), "rb") as f:
            b = f.read()
        own = lambda i: (i & 0xFFFFFF) | ((at if i >> 24 else 0) << 24)
        stack = [(24 + struct.unpack_from("<I", b, 4)[0], len(b), 0)]
        while stack:
            p, end, cell = stack.pop()
            while p < end:
                kind, size = b[p:p + 4], struct.unpack_from("<I", b, p + 4)[0]
                if kind == b"GRUP":
                    label, group = struct.unpack_from("<II", b, p + 8)
                    if group or b[p + 8:p + 12] not in (b"WRLD", b"DIAL", b"QUST", b"INFO", b"NAVI", b"PACK"):
                        stack.append((p + size, end, cell))
                        p, end, cell = p + 24, p + size, own(label) if group in (6, 8, 9) else cell
                        continue
                    p += size
                    continue
                flags, form = struct.unpack_from("<II", b, p + 8)
                here = cell in wanted if kind in (b"REFR", b"ACHR", b"ACRE") else kind not in (b"NAVM", b"PGRE", b"PMIS", b"LAND")
                if here:
                    d = b[p + 24:p + 24 + size]
                    d = zlib.decompress(d[4:]) if flags & 0x40000 else d
                    q, fields = 0, {}
                    while q + 6 <= len(d):
                        name, n = d[q:q + 4], struct.unpack_from("<H", d, q + 4)[0]
                        if name in (b"EDID", b"MODL", b"DATA", b"DNAM", b"NAME", b"XSCL", b"XRDS", b"XESP", b"FNAM"):
                            fields.setdefault(name, d[q + 6:q + 6 + n])
                        q += 6 + n
                    if kind == b"CELL" and text(fields, b"EDID") == cell_name:
                        wanted.add(own(form))
                    if kind in (b"REFR", b"ACHR", b"ACRE") and b"NAME" in fields:
                        fields[b"NAME"] = own(struct.unpack("<I", fields[b"NAME"])[0])
                    out[own(form)] = (kind, fields, flags, cell)
                p += 24 + size
    return out


def turn(angles):
    (a, b, c), s, k = [-v for v in angles], np.sin, np.cos
    return np.array([[1, 0, 0], [0, k(a), -s(a)], [0, s(a), k(a)]]) @ np.array([[k(b), 0, s(b)], [0, 1, 0], [-s(b), 0, k(b)]]) \
        @ np.array([[k(c), -s(c), 0], [s(c), k(c), 0], [0, 0, 1]])


def blocks(b):
    q = b.index(b"\n") + 10
    count = struct.unpack_from("<I", b, q)[0]
    q += 8
    for _ in range(3):
        q += 1 + b[q]
    kinds, names = struct.unpack_from("<H", b, q)[0], []
    q += 2
    for _ in range(kinds):
        n = struct.unpack_from("<I", b, q)[0]
        names.append(b[q + 4:q + 4 + n].decode())
        q += 4 + n
    which, sizes = struct.unpack_from(f"<{count}H", b, q), struct.unpack_from(f"<{count}I", b, q + 2 * count)
    q += 6 * count
    strings = struct.unpack_from("<I", b, q)[0]
    q += 8
    for _ in range(strings):
        q += 4 + struct.unpack_from("<I", b, q)[0]
    q += 4 + 4 * struct.unpack_from("<I", b, q)[0]
    out = []
    for w, n in zip(which, sizes):
        out.append((names[w & 0x7FFF], q))
        q += n
    return out


def geometry(b, kind, q):
    q += 4
    n = struct.unpack_from("<H", b, q)[0]
    q += 4
    take = lambda q, k: np.frombuffer(b, "<f4", n * k, q).reshape(n, k).astype(float)
    v = take(q + 1, 3)
    q += 1 + 12 * n
    flags, normals = struct.unpack_from("<HB", b, q)
    q += 3
    N = T = B = np.zeros((n, 3))
    if normals:
        N = take(q, 3)
        q += 12 * n
        if flags & 0xF000:
            T, B = take(q, 3), take(q + 12 * n, 3)
            q += 24 * n
    q += 16
    q += 1 + 16 * n * b[q]
    uv = take(q, 2) if flags & 63 else np.zeros((n, 2))
    q += 8 * n * (flags & 63) + 6
    if kind == "NiTriShapeData":
        return v, N, T, B, uv, np.frombuffer(b, "<u2", struct.unpack_from("<H", b, q)[0] * 3, q + 7).reshape(-1, 3)
    strips = struct.unpack_from("<H", b, q + 2)[0]
    lengths = struct.unpack_from(f"<{strips}H", b, q + 4)
    q += 5 + 2 * strips
    tris = []
    for n in lengths:
        s = struct.unpack_from(f"<{n}H", b, q)
        q += 2 * n
        tris += [(s[k + k % 2], s[k + 1 - k % 2], s[k + 2]) for k in range(n - 2) if len({s[k], s[k + 1], s[k + 2]}) == 3]
    return v, N, T, B, uv, np.array(tris).reshape(-1, 3)


def shapes(b):
    """Lit shapes: geometry, rotation and scale, offset, [texture, normal map], whether it has alpha; and how many others."""
    all_, out, others = blocks(b), [], []

    def walk(i, M, T):
        kind, q = all_[i]
        if kind in ("NiTriStripsData", "NiTriShapeData") or not (kind.endswith("Node") or kind in ("NiTriStrips", "NiTriShape", "BSSegmentedTriShape")):
            return
        p = q + 12 + 4 * struct.unpack_from("<I", b, q + 4)[0]
        if struct.unpack_from("<I", b, p)[0] & 1:
            return  # not shown
        t = np.array(struct.unpack_from("<13f", b, p + 4))
        n = struct.unpack_from("<I", b, p + 56)[0]
        props = [x for x in struct.unpack_from(f"<{n}i", b, p + 60) if x >= 0]
        p += 64 + 4 * n
        T, M = M @ t[:3] + T, M @ t[3:12].reshape(3, 3) * t[12]
        if kind.endswith("Node"):
            for c in struct.unpack_from(f"<{struct.unpack_from('<I', b, p)[0]}i", b, p + 4):
                if c >= 0:
                    walk(c, M, T)
            return
        lit, data = [x for x in props if all_[x][0] == "BSShaderPPLightingProperty"], struct.unpack_from("<i", b, p)[0]
        if not lit or data < 0:
            return others.append(i)
        w, names = all_[struct.unpack_from("<i", b, all_[lit[0]][1] + 34)[0]][1], []
        for _ in range(struct.unpack_from("<I", b, w)[0]):
            k = struct.unpack_from("<I", b, w + 4)[0]
            names.append(b[w + 8:w + 8 + k].decode("latin1").lower())
            w += 4 + k
        out.append((geometry(b, *all_[data]), M, T, names[:2], any(all_[x][0] == "NiAlphaProperty" for x in props)))

    walk(0, np.eye(3), np.zeros(3))
    return out, len(others)


def mips(b):
    """The mipmaps stored in a DDS file, RGBA 0-1."""
    h, w, n = struct.unpack_from("<I", b, 12)[0], struct.unpack_from("<I", b, 16)[0], max(1, struct.unpack_from("<I", b, 28)[0])
    if b[84:88] not in (b"DXT1", b"DXT3", b"DXT5"):
        m = [np.asarray(Image.open(io.BytesIO(b)).convert("RGBA")).astype("f4") / 255]
        while min(m[-1].shape[:2]) > 1:
            a = m[-1]
            m.append((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4)
        return m
    size, at, out = 8 if b[84:88] == b"DXT1" else 16, 128, []
    for _ in range(n):
        k, head = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * size, bytearray(b[:128])
        struct.pack_into("<II", head, 12, h, w)
        struct.pack_into("<I", head, 28, 1)
        out.append(np.asarray(Image.open(io.BytesIO(bytes(head) + b[at:at + k])).convert("RGBA")).astype("f4") / 255)
        at += k
        if h == w == 1:
            break
        h, w = max(1, h // 2), max(1, w // 2)
    return out


class Texture:
    """The game's filtering: per pixel, between mipmaps, up to ANISO samples along the longer side."""

    def __init__(self, m):
        self.size = np.array([x.shape[:2] for x in m])
        self.at = np.cumsum([0] + [a * b for a, b in self.size[:-1]])
        self.texels = np.concatenate([x.reshape(-1, 4) for x in m])

    def one(self, l, u, v):
        h, w = self.size[l].T
        x, y = u * w - .5, v * h - .5
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        p, q = (x - i)[:, None], (y - j)[:, None]
        g = lambda j, i: self.texels[self.at[l] + (j % h) * w + i % w]
        return (g(j, i) * (1 - p) + g(j, i + 1) * p) * (1 - q) + (g(j + 1, i) * (1 - p) + g(j + 1, i + 1) * p) * q

    def get(self, uv, dx, dy):
        s = self.size[0][::-1]
        dx, dy = dx * s, dy * s
        lx, ly = np.linalg.norm(dx, axis=1), np.linalg.norm(dy, axis=1)
        long, short = np.maximum(lx, ly), np.minimum(lx, ly)
        n = np.ceil(np.clip(long / np.maximum(short, 1e-6), 1, ANISO) - 1e-6).astype(int)
        lod = np.clip(np.log2(np.maximum(long / n, 1e-6)), 0, len(self.size) - 1)
        axis, out = np.where((lx > ly)[:, None], dx, dy) / s, np.zeros((len(uv), 4), "f4")
        for k in range(ANISO):
            o = n > k
            if not o.any():
                break
            c, l = uv[o] + axis[o] * ((k + .5) / n[o] - .5)[:, None], lod[o]
            a, f = np.floor(l).astype(int), (l - np.floor(l))[:, None]
            out[o] += (self.one(a, *c.T) * (1 - f) + self.one(np.minimum(a + 1, len(self.size) - 1), *c.T) * f) / n[o][:, None]
        return out


class Room:
    def __init__(self, data, view):
        self.view, self.files, self.textures = view, Archives(data), {}
        rec = records(data, view.get("plugins", ["FalloutNV.esm"]), view["cell"])
        self.rec = rec
        cell = next(i for i, r in rec.items() if r[0] == b"CELL" and text(r[1], b"EDID") == view["cell"])
        self.parts, self.lamps, people, missing, glow, parents = [], [], [], [], 0, []
        for form, (kind, f, flags, at) in rec.items():
            if at != cell or kind not in (b"REFR", b"ACHR", b"ACRE"):
                continue
            if kind != b"REFR":
                people.append(f"{form:08X}{' (off)' if flags & 0x800 else ''}")
                continue
            if flags & 0x820:
                continue
            if f.get(b"NAME") not in rec:
                if f.get(b"NAME", 0x800) < 0x800:
                    continue  # the engine's own invisible markers (rooms, portals), in no file
                missing.append(f"base of {form:08X}")
                continue
            base = rec[f[b"NAME"]]
            place = np.frombuffer(f[b"DATA"], "<f4", 6).astype(float)
            model = text(base[1], b"MODL").lower()
            if base[0] == b"LIGH":
                radius = view.get("radius", {}).get(text(base[1], b"EDID"), struct.unpack_from("<I", base[1][b"DATA"], 4)[0])
                radius += struct.unpack("<f", f[b"XRDS"])[0] if b"XRDS" in f else 0
                if radius > 0 and not struct.unpack_from("<I", base[1][b"DATA"], 12)[0] & 0x24:
                    self.lamps.append((form, place[:3], radius))
            if not model or "marker" in model or (view.get("hidden") and base[0] not in FIXED):
                continue
            if b"XESP" in f:
                parents.append(model)
            name, scale, R = "meshes\\" + model, struct.unpack("<f", f[b"XSCL"])[0] if b"XSCL" in f else 1.0, turn(place[3:])
            if name not in self.files.at:
                missing.append(model)
                continue
            lit, others = shapes(self.files.read(name))
            glow += others
            for (v, N, T, B, uv, tris), M, off, maps, alpha in lit:
                w = (R @ (M @ v.T + off[:, None]) * scale).T + place[:3]
                missing.extend(m for m in maps if m and m not in self.files.at)
                self.parts.append(dict(w=w, n=unit((R @ M @ N.T).T), t=unit((R @ M @ T.T).T), b=unit((R @ M @ B.T).T), uv=uv, tris=tris,
                                       maps=maps, file=model.split("\\")[-1], cover=alpha))
        changed = np.concatenate([p["w"] for p in self.parts if p["file"] in view["meshes"]])
        near = lambda l: np.linalg.norm(np.maximum(np.maximum(changed.min(0) - l[1], l[1] - changed.max(0)), 0)) < l[2]
        self.lamps = [l for l in self.lamps if near(l)]
        print(f"{len(self.parts)} lit shapes, {len(self.lamps)} lamps, {glow} unlit shapes left out (they add the same to every picture)")
        print("people in the cell, to be switched off:", ", ".join(people) or "none")
        if parents:
            print("shown or hidden by something else:", ", ".join(sorted(set(parents))))
        check(not missing, f"every model and texture found ({', '.join(sorted(set(missing))) or 'none missing'})")

    def texture(self, name):
        if name not in self.textures:
            self.textures[name] = Texture(mips(self.files.read(name)))
        return self.textures[name]

    def draw(self, cam, lamps):
        """Per pixel: position 0-2, normal, tangent, bitangent, normal map 12-15, texture 16-19, then each
        lamp's half vector as worked out at the corners. Which shape. What a shape with alpha covers."""
        nl = len(self.lamps) if lamps else 0
        depth, part, f = np.full((H, W), 1e9, "f4"), np.full((H, W), -1, "i4"), focal(cam) * H / 720
        G, UV, covered = np.zeros((H, W, 20 + 3 * nl), "f4"), np.zeros((H, W, 6), "f4"), np.zeros((H, W), bool)
        for index, p in sorted(enumerate(self.parts), key=lambda i: i[1]["cover"]):
            w = p["w"]
            V = unit(cam[:3] - w)
            at = np.hstack([w, p["n"], p["t"], p["b"], p["uv"]] + [unit(unit(l - w) + V) for _, l, _ in self.lamps[:nl]])
            x, y, z = seen(w, cam)
            tris, extra = p["tris"].tolist(), []
            for a in [a for a in tris if min(y[a]) < 4 < max(y[a])]:  # cut off 4 units before the eye
                loop = []
                for i, j in zip(a, a[1:] + a[:1]):
                    if y[i] >= 4:
                        loop.append(i)
                    if (y[i] < 4) != (y[j] < 4):
                        extra.append(at[i] + (at[j] - at[i]) * (4 - y[i]) / (y[j] - y[i]))
                        loop.append(len(at) + len(extra) - 1)
                tris += [[loop[0], loop[i], loop[i + 1]] for i in range(1, len(loop) - 1)]
            if extra:
                at = np.vstack([at, extra])
                x, y, z = seen(at[:, :3], cam)
            picture = self.texture(p["maps"][0]) if p["cover"] and p["maps"][0] in self.files.at else None
            for a in map(np.array, tris):
                d = y[a]
                if (d < 3.99).any():
                    continue
                px, py = W / 2 + f * x[a] / d, H / 2 - f * z[a] / d
                x0, x1, y0, y1 = max(0, int(px.min())), min(W - 1, int(px.max()) + 1), max(0, int(py.min())), min(H - 1, int(py.max()) + 1)
                area, q = (px[1] - px[0]) * (py[2] - py[0]) - (px[2] - px[0]) * (py[1] - py[0]), at[a]
                face = np.cross(q[1, :3] - q[0, :3], q[2, :3] - q[0, :3])
                if x0 > x1 or y0 > y1 or abs(area) < 1e-6 or (face @ (cam[:3] - q[0, :3])) * np.sign(face @ q[:, 3:6].sum(0)) <= 0:
                    continue
                gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)

                def share(gx, gy):
                    l1 = ((gx - px[0]) * (py[2] - py[0]) - (px[2] - px[0]) * (gy - py[0])) / area
                    l2 = ((px[1] - px[0]) * (gy - py[0]) - (gx - px[0]) * (py[1] - py[0])) / area
                    return np.stack([1 - l1 - l2, l1, l2], -1)
                k = share(gx, gy)
                inv = (k / d).sum(-1)
                D, box = 1 / np.where(inv > 0, inv, 1e-9), np.s_[y0:y1 + 1, x0:x1 + 1]
                ok = (k >= 0).all(-1) & (D < depth[box] * (1.01 if p["cover"] else 1))
                if not ok.any():
                    continue

                def place(k):
                    s = k / d
                    return (s @ q[:, 12:14]) / s.sum(-1)[:, None]
                c = place(k[ok])
                uv = np.hstack([c, place(share(gx[ok] + 1, gy[ok])) - c, place(share(gx[ok], gy[ok] + 1)) - c])
                if p["cover"]:
                    covered[box][ok] |= True if picture is None else picture.get(uv[:, :2], uv[:, 2:4], uv[:, 4:])[:, 3] > .02
                    continue
                r = (k[ok] / d * D[ok][:, None]) @ q
                depth[box][ok], part[box][ok], UV[box][ok] = D[ok], index, uv
                G[box][ok] = np.hstack([r[:, :12], np.zeros((len(r), 8)), r[:, 14:]])
        for which, at in ((1, 12), (0, 16)):
            for name in {p["maps"][which] for p in self.parts}:
                ys, xs = np.nonzero(np.isin(part, [i for i, p in enumerate(self.parts) if p["maps"][which] == name]))
                for s in range(0, len(ys) if name in self.files.at else 0, 300000):
                    e = np.s_[ys[s:s + 300000], xs[s:s + 300000]]
                    u = UV[e].astype(float)
                    G[..., at:at + 4][e] = self.texture(name).get(u[:, :2], u[:, 2:4], u[:, 4:])
        return G, part, covered


def focal(cam):
    return 360 * (4 / 3) / np.tan(np.radians(37.5)) * np.exp(cam[6])


def seen(p, cam):
    """Right, ahead and up of the eye. cam: eye, heading, pitch, roll, log of the zoom."""
    d = p - cam[:3]
    (sh, sp, sr), (ch, cp, cr) = np.sin(cam[3:6]), np.cos(cam[3:6])
    x, y, z = ch * d[..., 0] - sh * d[..., 1], sh * d[..., 0] + ch * d[..., 1], d[..., 2]
    y, z = cp * y + sp * z, cp * z - sp * y
    return cr * x + sr * z, y, cr * z - sr * x


def down(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def blur(a, k):
    c = np.cumsum(np.cumsum(np.pad(a.astype(float), ((k + 1, k), (k + 1, k)), "edge"), 0), 1)
    s = 2 * k + 1
    return (c[s:, s:] - c[:-s, s:] - c[s:, :-s] + c[:-s, :-s]) / s / s


# --- Lining the camera up by the plain picture ------------------------------------------------

def nudge(a, b, R):
    """How far b's picture lies from a's (down, right), to a fraction of a pixel, and the match."""
    u = a[R:-R, R:-R]
    u = (u - u.mean()) / u.std()
    c = np.zeros((2 * R + 1, 2 * R + 1))
    for i in range(2 * R + 1):
        for j in range(2 * R + 1):
            v = b[i:b.shape[0] - 2 * R + i, j:b.shape[1] - 2 * R + j]
            c[i, j] = (u * (v - v.mean())).mean() / max(v.std(), 1e-9)
    i, j = np.unravel_index(c.argmax(), c.shape)
    if i in (0, 2 * R) or j in (0, 2 * R):
        return None
    q = lambda a, b, c: .5 * (a - c) / (a - 2 * b + c)
    return i - R + q(c[i - 1, j], c[i, j], c[i + 1, j]), j - R + q(c[i, j - 1], c[i, j], c[i, j + 1]), c.max()


def lamp_light(G, lamps):
    """The plain light of each lamp of strength 1."""
    N, out = bumps(G), []
    for _, l, radius in lamps:
        L = l - G[..., :3]
        d = np.linalg.norm(L, axis=-1)
        out.append((np.clip(1 - (d / radius) ** 2, 0, 1) * np.clip((N * L).sum(-1) / d, 0, 1)).astype("f4"))
    return np.stack(out, -1)


def line_up(room, cam, plain, light):
    """Match tiles of the plain picture with the drawn room, and fit the camera: two rounds with the
    textures alone, then two with the plain light of the lamps on them. Never with the highlight."""
    gray = np.log(plain.mean(2) + 4)
    B = gray - blur(gray, 8)
    for R, strict in ((12, .5), (4, .6), (2, .6), (2, .6)):
        G, part, covered = room.draw(cam, False)
        p, hid, drawn = part[::2, ::2], covered[::2, ::2], G[..., 16:19]
        if R == 2:
            lit, own = lamp_light(G, room.lamps), np.array([q["file"] in room.view["meshes"] for q in room.parts] + [False])
            use = own[p] & ~hid & (light.max(2) < 250) & (plain.min(2) > 2)
            level = plain_light(down(drawn)[use], down(lit)[use], light[use])[0]
            drawn = drawn * np.minimum(np.maximum(level[0] + lit @ level[1:], 0) / 255, 1)
        g = np.log(down(drawn).mean(2) * (255 if R == 2 else 120) + 4)
        A, P, f, tried = g - blur(g, 8), down(G[..., :3]), [], 0
        for y in range(0, 720 - 64, 40):
            for x in range(0, 1280 - 90, 60):
                b, c = np.s_[y:y + 64, x:x + 90], (y + 32, x + 45)
                if p[c] < 0 or (p[b] != p[c]).any() or hid[b].mean() > .1 or A[b].std() < .03 or plain[b].mean() < 6:
                    continue
                tried += 1
                r = nudge(A[b], B[b], R)
                if r and r[2] > strict:
                    f.append((*P[c], c[1] + .5 + r[1], c[0] + .5 + r[0], r[2]))
        f = np.array(f).reshape(-1, 6)
        if len(f) < 8:
            return cam, len(f), tried, 99., 0.

        def off(c):
            x, y, z = seen(f[:, :3], c)
            return np.concatenate([(640 + focal(c) * x / y - f[:, 3]) * f[:, 5], (360 - focal(c) * z / y - f[:, 4]) * f[:, 5]])
        step, lam, soft = np.array([1, 1, 1, .001, .001, .001, .001]), 1e-3, .15 * max(R / 2, 1)
        cost, r = lambda r: (np.sqrt(1 + (r / soft) ** 2) - 1).sum(), off(cam)
        for _ in range(80):
            J, w = np.stack([(off(cam + e) - off(cam - e)) / .02 for e in np.diag(step * .01)], 1), 1 / np.sqrt(1 + (r / soft) ** 2)
            M = J.T @ (w[:, None] * J)
            t = cam + step * np.linalg.solve(M + lam * np.diag(np.diag(M) + 1e-12), -J.T @ (w * r))
            if cost(off(t)) < cost(r):
                cam, r, lam = t, off(t), max(lam / 5, 1e-9)
            else:
                lam *= 6
                if lam > 1e6:
                    break
    return cam, len(f), tried, float(np.median(abs(r))), float(f[:, 5].mean())


# --- The formulas ------------------------------------------------------------------------

def bumps(G):
    m = G[..., 12:15] * 2 - 1
    return unit(unit(G[..., 9:12]) * m[..., :1] + unit(G[..., 6:9]) * m[..., 1:2] + unit(G[..., 3:6]) * m[..., 2:])


FORMS = ["corner", "corner, times N.L", "corner, not normalized", "corner, no mask", "corner, no normal map", "pixel", "pixel, times N.L", "pixel, reflected ray"]


def lobes(G, lamps, eye, form, gloss):
    """The highlight of each lamp of strength 1, by formula."""
    N, V, out = unit(G[..., 3:6]) if form == "corner, no normal map" else bumps(G), unit(eye - G[..., :3]), []
    for i, (_, p, radius) in enumerate(lamps):
        L = p - G[..., :3]
        d = np.linalg.norm(L, axis=-1)
        if d.min() >= radius:
            out.append(np.zeros(d.shape))
            continue
        L, corner = L / d[..., None], G[..., 20 + 3 * i:23 + 3 * i]
        half = unit(L + V) if form.startswith("pixel") else corner if form == "corner, not normalized" else unit(corner)
        c = np.clip((N * half).sum(-1), 0, 1)
        if form == "pixel, reflected ray":
            c = np.clip(((2 * (N * L).sum(-1)[..., None] * N - L) * V).sum(-1), 0, 1)
        c = c ** gloss * np.clip(1 - (d / radius) ** 2, 0, 1) * ((G[..., 3:6] * L).sum(-1) > 0)
        if form.endswith("times N.L"):
            c = c * np.clip((N * L).sum(-1), 0, 1)
        out.append(c if form == "corner, no mask" else c * G[..., 15])
    return np.stack(out, -1)


def fit(X, Y):
    """One strength per lamp and channel, never below 0; how much of Y it explains, by glossiness."""
    A, B = np.concatenate(X), np.concatenate(Y)
    keep = [i for i in range(A.shape[1]) if A[:, i].any()]
    while True:
        k = np.linalg.lstsq(A[:, keep], B, rcond=None)[0]
        bad = [i for i, row in zip(keep, k) if row.mean() < 0]
        if not bad or len(bad) == len(keep):
            break
        keep = [i for i in keep if i not in bad]
    share = lambda x, y: 1 - ((y - x[:, keep] @ k) ** 2).sum() / ((y - y.mean(0)) ** 2).sum()
    return share(A, B), [share(x, y) for x, y in zip(X, Y)], dict(zip(keep, k))


def plain_light(albedo, light, plain):
    """The plain picture as texture x min(1, even light + each lamp x strength): the strengths per lamp."""
    X, out, drawn = np.hstack([np.ones((len(light), 1)), light]), [], np.zeros_like(plain)
    for c in range(3):
        t, y, free = albedo[:, c], plain[:, c], np.ones(len(plain), bool)
        for _ in range(8):
            k = np.linalg.lstsq(X[free] * t[free, None], y[free], rcond=None)[0]
            s = X @ k
            now = s < 255 * .98
            if now.sum() < 2000 or (now == free).all():
                break
            free = now
        out.append(k)
        drawn[:, c] = t * np.minimum(s, 255)
    return np.array(out).T, 1 - ((plain - drawn) ** 2).sum() / ((plain - plain.mean(0)) ** 2).sum()


def grading(rec, form):
    """Undo the image space's saturation, tint, brightness and contrast."""
    v = struct.unpack_from("<33f", rec[form][1][b"DNAM"])
    (sat, middle, contrast, bright), tint, amount = v[25:29], np.array(v[29:32]), v[32]
    M = contrast * bright * ((1 - amount) * np.eye(3) + amount * np.outer(tint, LW)) @ (sat * np.eye(3) + (1 - sat) * np.outer(np.ones(3), LW))
    return np.linalg.inv(M), (contrast - 1) * middle


def main():
    data, folder, name = sys.argv[1:4]
    view = VIEWS[name]
    names = view["pictures"] if isinstance(view["pictures"], dict) else {g: f"{view['pictures']}{g}" for g in (*GLOSSES, 2000)}
    pictures = {g: np.asarray(Image.open(os.path.join(folder, n + ".png")).convert("RGB").resize((1280, 720), Image.BOX)).astype(float) for g, n in names.items()}
    room = Room(data, view)
    back, lift = grading(room.rec, view["shared"])
    room.rec = None
    cam = np.array([*view["eye"], np.radians(view["heading"]), 0, 0, np.log(.99)], float)
    cam, matched, tried, error, match = line_up(room, cam, pictures[2000], (pictures[2000] / 255 + lift) @ back.T * 255)
    moved = np.linalg.norm(cam[:3] - view["eye"])
    check(matched >= 20 and matched >= .5 * tried, f"the plain picture looks like the drawn room in {matched} of {tried} places (at least 20, and half), mean match {match:.2f}")
    check(error <= .3, f"camera lined up by the plain picture to {error:.3f} pixels (at most 0.3)")
    check(moved < 15, f"eye {moved:.1f} units from the one asked for (at most 15): {cam[:3].round(1)}")
    G, part, covered = room.draw(cam, True)
    p = part[::2, ::2]
    hid = blur(covered[::2, ::2] | covered[1::2, ::2] | covered[::2, 1::2] | covered[1::2, 1::2], 2) > 1e-6
    still = np.array([q["file"] not in view["meshes"] for q in room.parts] + [False])[p]
    still = (blur(~still, 3) < 1e-6) & (pictures[2000].max(2) < 200)
    for g in GLOSSES:
        a, b = 1., 0.
        if still.sum() > 2000:
            keep = still
            for _ in range(4):
                a, b = np.polyfit(pictures[2000][keep].mean(1), pictures[g][keep].mean(1), 1)
                off = abs(pictures[g].mean(2) - a * pictures[2000].mean(2) - b)
                keep = still & (off <= max(1.5, 2 * np.median(off[keep])))
        check(abs(a - 1) < .25 and abs(b) < 3, f"glossiness {g}: the unchanged things are {a:.3f} times the plain picture {b:+.2f} (within 25%, undone)")
        pictures[g] = (pictures[g] - b) / a
    light = {g: (v / 255 + lift) @ back.T * 255 for g, v in pictures.items()}
    clear = (np.max([v.max(2) for v in light.values()], 0) < .97 * 255) & (np.min([v.min(2) for v in pictures.values()], 0) > 2)
    whole = (p == part[1::2, 1::2]) & (p == part[1::2, ::2]) & (p == part[::2, 1::2])
    on = np.array([q["file"] in view["meshes"] and q["maps"][1].endswith(view["wall"]) for q in room.parts] + [False])[p] & whole
    seen_, on = on.sum(), on & clear & ~hid
    check(on.sum() >= 50000, f"{on.sum()} pixels to compare (at least 50000); {seen_ - on.sum()} of the surface covered, too bright or too dark")
    if wrong:
        print("\nINVALID PICTURES, no verdict:\n  " + "\n  ".join(wrong))
        if "--anyway" not in sys.argv:
            sys.exit(2)
        print("(the scores below are for finding the fault only)")
    lit, plain = down(lamp_light(G, room.lamps))[on], light[2000][on]
    level, explained = plain_light(down(G[..., 16:19])[on], lit, plain)
    added, scores = [(light[g] - light[2000])[on] for g in GLOSSES], {}
    points = np.stack([G[i::2, j::2][on] for i in (0, 1) for j in (0, 1)], 1)  # the four drawn pixels of each compared one
    del G
    for form in FORMS:
        scores[form] = fit([lobes(points, room.lamps, cam[:3], form, g).mean(1) for g in GLOSSES], added)
    print(f"\n{name}: {on.sum()} pixels\n{'formula':26}{'all':>7}" + "".join(f"{'gloss ' + str(g):>10}" for g in GLOSSES))
    for form, (r, each, _) in scores.items():
        print(f"{form:26}{r:7.3f}" + "".join(f"{e:10.3f}" for e in each))
    print(f"\nplain light: explains {explained:.3f} of the plain picture")
    for i, k in scores["corner"][2].items():
        mean = lit[:, i].mean()
        print(f"lamp {room.lamps[i][0]:08X}: shine/plain {k[:2].sum() / max(level[i + 1][:2].sum(), 1):.2f} (red and green; its plain light reaches {mean:.2f} on average)")


if __name__ == "__main__":
    main()
