#!/usr/bin/env python3
"""Write tower.glb: a small wooden watch tower built from boxes and a pyramid roof, in plain Python (no libraries).
The model is ours, so it carries no third-party licence. Any glTF/GLB from Blender etc. works the same way.

glTF axes: +Y up, +X right, -Z forward; metres. The origin is the middle of the tower's foot (it stands on y = 0).
"""
import json
import os
import struct


def box(center, size, color):
    """Six faces, each with its own four corners (flat shading needs a normal per face)."""
    cx, cy, cz = center
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    faces = []
    for axis in range(3):
        for sign in (1, -1):
            n = [0.0, 0.0, 0.0]
            n[axis] = float(sign)
            u, v = [(1, 2), (2, 0), (0, 1)][axis]
            corners = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = [0.0, 0.0, 0.0]
                p[axis] = sign
                p[u], p[v] = a, b
                corners.append((cx + p[0] * hx, cy + p[1] * hy, cz + p[2] * hz))
            if sign < 0:
                corners.reverse()           # keep the winding counter-clockwise seen from outside
            faces.append((corners, n))
    return color, faces


def pyramid(y0, y1, half, color):
    """Square base at height y0 (side 2*half), apex at y1."""
    apex = (0.0, y1, 0.0)
    base = [(-half, y0, -half), (half, y0, -half), (half, y0, half), (-half, y0, half)]
    faces = []
    for i in range(4):
        a, b = base[i], base[(i + 1) % 4]
        tri = [b, a, apex]
        ux, uy, uz = (a[k] - b[k] for k in range(3))
        vx, vy, vz = (apex[k] - b[k] for k in range(3))
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        ln = sum(c * c for c in n) ** 0.5
        faces.append((tri, [c / ln for c in n]))
    faces.append(([base[3], base[2], base[1], base[0]], [0.0, -1.0, 0.0]))
    return color, faces


def tower():
    wood, dark, roof = (0.55, 0.38, 0.22), (0.35, 0.24, 0.14), (0.45, 0.12, 0.10)
    parts = []
    for x in (-1.1, 1.1):                                    # four legs, 5 m
        for z in (-1.1, 1.1):
            parts.append(box((x, 2.5, z), (0.2, 5.0, 0.2), dark))
    parts.append(box((0, 5.05, 0), (2.8, 0.1, 2.8), wood))  # platform
    for x, z, sx, sz in ((0, -1.35, 2.8, 0.08), (0, 1.35, 2.8, 0.08), (-1.35, 0, 0.08, 2.8), (1.35, 0, 0.08, 2.8)):
        parts.append(box((x, 5.6, z), (sx, 1.0, sz), wood))  # railing walls
    for x in (-1.3, 1.3):                                    # roof posts
        for z in (-1.3, 1.3):
            parts.append(box((x, 6.3, z), (0.12, 2.4, 0.12), dark))
    parts.append(pyramid(7.5, 9.0, 1.8, roof))
    return parts


def write_glb(parts, path):
    by_color = {}
    for color, faces in parts:
        by_color.setdefault(color, []).extend(faces)
    blob = bytearray()
    views, accessors, prims, materials = [], [], [], []

    def add_view(data, target):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
        blob.extend(data)
        return len(views) - 1

    for color, faces in by_color.items():
        pos, nrm, idx = [], [], []
        for corners, n in faces:
            base = len(pos)
            pos.extend(corners)
            nrm.extend([n] * len(corners))
            for k in range(1, len(corners) - 1):           # fan of triangles
                idx.extend((base, base + k, base + k + 1))
        pv = add_view(b"".join(struct.pack("<3f", *p) for p in pos), 34962)
        nv = add_view(b"".join(struct.pack("<3f", *n) for n in nrm), 34962)
        iv = add_view(b"".join(struct.pack("<I", i) for i in idx), 34963)
        mins = [min(p[k] for p in pos) for k in range(3)]
        maxs = [max(p[k] for p in pos) for k in range(3)]
        accessors += [{"bufferView": pv, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": mins, "max": maxs},
                      {"bufferView": nv, "componentType": 5126, "count": len(nrm), "type": "VEC3"},
                      {"bufferView": iv, "componentType": 5125, "count": len(idx), "type": "SCALAR"}]
        materials.append({"pbrMetallicRoughness": {"baseColorFactor": [*color, 1.0], "metallicFactor": 0.0,
                                                   "roughnessFactor": 0.9}})
        a = len(accessors)
        prims.append({"attributes": {"POSITION": a - 3, "NORMAL": a - 2}, "indices": a - 1, "material": len(materials) - 1})

    while len(blob) % 4:
        blob.append(0)
    gltf = {"asset": {"version": "2.0", "generator": "rotonyx example"}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": "tower"}], "meshes": [{"primitives": prims}], "materials": materials,
            "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    with open(path, "wb") as f:
        f.write(out)


if __name__ == "__main__":
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tower.glb")
    write_glb(tower(), path)
    print("wrote", path, os.path.getsize(path), "bytes")
