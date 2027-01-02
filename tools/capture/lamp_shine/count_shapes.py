#!/usr/bin/env python3
"""Counts the lit shapes that the lamps' highlight reaches, in every mesh archive of a Data folder.

python count_shapes.py <Data dir>

A shape counts by its own flags and its normal map's format: a map stored without alpha (DXT1)
holds no mask."""
import collections
import multiprocessing
import struct
import sys
import zlib

from shine import Archives, blocks

PARTS = 16


def start(files, name):
    """The first bytes of a file in an archive, enough for a texture's header."""
    path, flags, size, offset = files.at[name]
    with open(path, "rb") as f:
        f.seek(offset)
        b = f.read(4096)
    if flags & 0x100:
        b = b[1 + b[0]:]
    return zlib.decompressobj().decompress(b[4:], 128) if bool(flags & 4) != bool(size & 0x40000000) else b


def count(job):
    data, part = job
    files, formats = Archives(data), {}
    shapes, models, unread = collections.Counter(), collections.defaultdict(set), 0

    def mask(name):
        if name not in formats:
            formats[name] = "missing" if name not in files.at else "no" if start(files, name)[84:88] == b"DXT1" else "yes"
        return formats[name]

    names = sorted(n for n in files.at if n.endswith(".nif"))
    for model in names[part::PARTS]:
        try:
            b = files.read(model)
            all_ = blocks(b)
            for kind, q in all_:
                if kind not in ("NiTriStrips", "NiTriShape"):
                    continue
                p = q + 12 + 4 * struct.unpack_from("<I", b, q + 4)[0]
                n = struct.unpack_from("<I", b, p + 56)[0]
                lit = [x for x in struct.unpack_from(f"<{n}i", b, p + 60) if x >= 0 and all_[x][0] == "BSShaderPPLightingProperty"]
                if not lit:
                    continue
                s, name = all_[lit[0]][1], ""
                flags, textures = struct.unpack_from("<I", b, s + 18)[0], struct.unpack_from("<i", b, s + 34)[0]
                if textures >= 0:
                    w = all_[textures][1]
                    if struct.unpack_from("<I", b, w)[0] > 1:
                        w += 8 + struct.unpack_from("<I", b, w + 4)[0]
                        name = b[w + 4:w + 4 + struct.unpack_from("<I", b, w)[0]].decode("latin1").lower()
                key = (bool(flags & 1), mask(name) if name else "none", bool(flags & 2), bool(flags & 1 << 7), bool(flags & 1 << 18))
                shapes[key] += 1
                models[key].add(model)
        except Exception:
            unread += 1
    return shapes, models, len(names[part::PARTS]), unread


def main():
    shapes, models, read, unread = collections.Counter(), collections.defaultdict(set), 0, 0
    with multiprocessing.Pool() as pool:
        for s, m, n, u in pool.imap_unordered(count, [(sys.argv[1], i) for i in range(PARTS)]):
            shapes += s
            read, unread = read + n, unread + u
            for k, v in m.items():
                models[k] |= v
    print(f"{read} model files, {unread} of them not readable here")

    def line(what, want):
        keys = [k for k in shapes if want(*k)]
        print(f"{what:74}{sum(shapes[k] for k in keys):7} shapes{len(set().union(*(models[k] for k in keys))):7} files")
    on = lambda spec, alpha, skin, env, hair: spec and alpha == "yes" and not skin and not hair
    line("Specular flag, normal map with alpha, unskinned, not hair (gets the highlight)", on)
    line("  of them with the environment map flag", lambda *k: on(*k) and k[3])
    line("the same, but hair (left alone)", lambda s, a, k, e, h: s and a == "yes" and not k and h)
    line("the same, but skinned (left alone)", lambda s, a, k, e, h: s and a == "yes" and k)
    line("no Specular flag, normal map with alpha, unskinned (left alone)", lambda s, a, k, e, h: not s and a == "yes" and not k)
    line("Specular flag, normal map without alpha, unskinned (left alone)", lambda s, a, k, e, h: s and a == "no" and not k)
    line("Specular flag, unskinned, normal map in no archive", lambda s, a, k, e, h: s and a == "missing" and not k)


if __name__ == "__main__":
    main()
