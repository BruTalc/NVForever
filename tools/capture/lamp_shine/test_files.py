#!/usr/bin/env python3
"""The altered meshes and the plugin for the original's pictures that shine.py compares.

python test_files.py <Data dir> <output folder> <view>     (the views of shine.py)

Writes G2, G10, G60 and G2000, each with the room's models at that one glossiness, and
lamp_shine.esp: bloom off, in the storage room a lamp that reaches farther, in the hideout and the
pump station the storage room's image space and what is not fixed furniture hidden.
All of it is altered game data: private, never for a repository or a download."""
import os
import struct
import sys
import zlib

from shine import FIXED, VIEWS, Archives, blocks

BLOOM = (b"DNAM", 24, "<f", 0.0)  # an image space's bright scale
at = lambda b, p: struct.unpack_from("<I", b, p)[0]


def unpack(record):
    flags, d, q, out = at(record, 8), record[24:], 0, []
    if flags & 0x40000:
        d = zlib.decompress(d[4:])
    while q < len(d):
        n = struct.unpack_from("<H", d, q + 4)[0]
        out.append([d[q:q + 4], d[q + 6:q + 6 + n]])
        q += 6 + n
    return flags & ~0x40000, out


def field(name, value):
    return name + struct.pack("<H", len(value)) + value


def pack(record, flags, fields):
    d = b"".join(field(*f) for f in fields)
    return record[:4] + struct.pack("<II", len(d), flags) + record[12:24] + d


def group(label, body):
    """label: the sixteen bytes after a group's size."""
    return b"GRUP" + struct.pack("<I", 24 + len(body)) + label + body


def each(b, p, end, groups=()):
    """Every record with the places of the groups around it."""
    while p < end:
        if b[p:p + 4] == b"GRUP":
            yield from each(b, p + 24, p + at(b, p + 4), (*groups, p))
            p += at(b, p + 4)
        else:
            yield groups, p
            p += 24 + at(b, p + 4)


def altered(b, kind, form, change):
    """One record with one value changed, in a group of its own."""
    p = next(p for _, p in each(b, 24 + at(b, 4), len(b)) if b[p:p + 4] == kind and at(b, p + 12) == form)
    record = b[p:p + 24 + at(b, p + 4)]
    flags, fields = unpack(record)
    name, offset, form, value = change
    for f in fields:
        if f[0] == name:
            d = bytearray(f[1])
            struct.pack_into(form, d, offset, value)
            f[1] = bytes(d)
            break
    return group(kind + bytes(12), pack(record, flags, fields))


def emptied(b, cell_name, image, hide):
    """The cell with that image space, and with everything of the types `hide` hidden but fixed furniture."""
    kinds, cell = {}, None
    everything = list(each(b, 24 + at(b, 4), len(b)))
    for groups, p in everything:
        kinds[at(b, p + 12)] = b[p:p + 4]
        if b[p:p + 4] == b"CELL" and dict(unpack(b[p:p + 24 + at(b, p + 4)])[1]).get(b"EDID") == cell_name.encode() + b"\0":
            cell = groups, p
    groups, p = cell
    record = b[p:p + 24 + at(b, p + 4)]
    flags, fields = unpack(record)
    fields = [[k, struct.pack("<I", image) if k == b"XCIM" else v] for k, v in fields]
    label, inside, hidden = lambda g: b[g + 8:g + 24], {}, 0
    for around, q in everything:
        if len(around) == len(groups) + 2 and at(b, around[-2] + 8) == at(b, p + 12) and b[q:q + 4] in hide:
            r = b[q:q + 24 + at(b, q + 4)]
            f, own = unpack(r)
            if kinds.get(at(dict(own)[b"NAME"], 0)) not in FIXED:
                inside[around[-2:]] = inside.get(around[-2:], b"") + pack(r, f | 0x800, own)
                hidden += 1
    children = next(iter(inside))[0]
    d = pack(record, flags, fields) + group(label(children), b"".join(group(label(g), r) for (_, g), r in inside.items()))
    for g in groups[::-1]:
        d = group(label(g), d)
    print(f"{hidden} placed things hidden")
    return d


def main():
    data, out, name = sys.argv[1:4]
    view = VIEWS[name]
    files = Archives(data)
    for model in sorted(n for n in files.at if n.endswith(".nif") and n.split("\\")[-1] in view["meshes"]):
        b = files.read(model)
        for gloss in (2, 10, 60, 2000):
            a, count = bytearray(b), 0
            for kind, q in blocks(b):
                if kind == "NiMaterialProperty":
                    struct.pack_into("<f", a, q + 12 + 4 * at(b, q + 4) + 24, gloss)
                    count += 1
            path = os.path.join(out, f"G{gloss}", *model.split("\\"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(a)
        print(f"{model}: {count} materials, each at 2, 10, 60 and 2000")
    masters = view.get("plugins", ["FalloutNV.esm"])
    b = {m: open(os.path.join(data, m), "rb").read() for m in masters}
    parts = [altered(b[masters[-1]], b"IMGS", view["shared"], BLOOM)]
    for lamp, radius in view.get("radius", {}).items():
        b0 = b[masters[0]]
        form = next(at(b0, p + 12) for _, p in each(b0, 24 + at(b0, 4), len(b0)) if b0[p:p + 4] == b"LIGH" and b0[p + 30:].startswith(lamp.encode() + b"\0"))
        parts.insert(0, altered(b0, b"LIGH", form, (b"DATA", 4, "<I", radius)))
    if "hidden" in view:
        parts.append(emptied(b[masters[0]], view["cell"], view["shared"], view["hidden"]))
    body = b"".join(parts)
    head = field(b"HEDR", struct.pack("<fiI", 1.34, sum(1 for _ in each(body, 0, len(body))), 0x800)) + field(b"CNAM", b"test\0")
    head += b"".join(field(b"MAST", m.encode() + b"\0") + field(b"DATA", bytes(8)) for m in masters)
    with open(os.path.join(out, "lamp_shine.esp"), "wb") as f:
        f.write(b"TES4" + struct.pack("<IIIIHH", len(head), 0, 0, 0, 15, 0) + head + body)
    print("lamp_shine.esp written")


if __name__ == "__main__":
    main()
