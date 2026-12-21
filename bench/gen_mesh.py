#!/usr/bin/env python3
"""Deterministic synthetic OBJ/PLY mesh & adversarial input generator (stdlib only)."""

from __future__ import annotations

import argparse
import math
import pathlib
import struct
import sys
from typing import List, Tuple

Vec3 = Tuple[float, float, float]
Vec2 = Tuple[float, float]
Tri = Tuple[int, int, int]


def make_cube() -> Tuple[List[Vec3], List[Vec2], List[Tri]]:
    verts: List[Vec3] = [
        (-1.0, -1.0, -1.0),
        (1.0, -1.0, -1.0),
        (1.0, 1.0, -1.0),
        (-1.0, 1.0, -1.0),
        (-1.0, -1.0, 1.0),
        (1.0, -1.0, 1.0),
        (1.0, 1.0, 1.0),
        (-1.0, 1.0, 1.0),
    ]
    uvs: List[Vec2] = [
        (0.0, 0.0),
        (1.0, 0.0),
        (1.0, 1.0),
        (0.0, 1.0),
        (0.0, 0.0),
        (1.0, 0.0),
        (1.0, 1.0),
        (0.0, 1.0),
    ]
    tris: List[Tri] = [
        (0, 2, 1), (0, 3, 2),  # -Z
        (4, 5, 6), (4, 6, 7),  # +Z
        (0, 1, 5), (0, 5, 4),  # -Y
        (2, 3, 7), (2, 7, 6),  # +Y
        (0, 4, 7), (0, 7, 3),  # -X
        (1, 2, 6), (1, 6, 5),  # +X
    ]
    return verts, uvs, tris


def _normalize(v: Vec3) -> Vec3:
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length == 0.0:
        return (0.0, 0.0, 0.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def make_icosphere(target_triangles: int) -> Tuple[List[Vec3], List[Vec2], List[Tri]]:
    t = (1.0 + math.sqrt(5.0)) / 2.0
    verts: List[Vec3] = [
        _normalize((-1, t, 0)), _normalize((1, t, 0)),
        _normalize((-1, -t, 0)), _normalize((1, -t, 0)),
        _normalize((0, -1, t)), _normalize((0, 1, t)),
        _normalize((0, -1, -t)), _normalize((0, 1, -t)),
        _normalize((t, 0, -1)), _normalize((t, 0, 1)),
        _normalize((-t, 0, -1)), _normalize((-t, 0, 1)),
    ]
    tris: List[Tri] = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]
    subdivisions = 0
    while len(tris) < target_triangles and subdivisions < 8:
        midpoint_cache = {}
        new_tris: List[Tri] = []

        def midpoint(a: int, b: int) -> int:
            key = (a, b) if a < b else (b, a)
            if key in midpoint_cache:
                return midpoint_cache[key]
            va, vb = verts[a], verts[b]
            idx = len(verts)
            verts.append(_normalize(((va[0] + vb[0]) * 0.5, (va[1] + vb[1]) * 0.5, (va[2] + vb[2]) * 0.5)))
            midpoint_cache[key] = idx
            return idx

        for a, b, c in tris:
            ab = midpoint(a, b)
            bc = midpoint(b, c)
            ca = midpoint(c, a)
            new_tris.extend([(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)])
        tris = new_tris
        subdivisions += 1

    uvs: List[Vec2] = []
    for x, y, z in verts:
        u = 0.5 + math.atan2(z, x) / (2.0 * math.pi)
        v = 0.5 - math.asin(max(-1.0, min(1.0, y))) / math.pi
        uvs.append((u, v))
    return verts, uvs, tris


def make_torus(target_triangles: int, major_r: float = 1.0, minor_r: float = 0.35) -> Tuple[List[Vec3], List[Vec2], List[Tri]]:
    quads = max(16, target_triangles // 2)
    major_seg = max(8, int(round(math.sqrt(quads * 2.0))))
    minor_seg = max(6, int(round(quads / major_seg)))
    verts: List[Vec3] = []
    uvs: List[Vec2] = []
    tris: List[Tri] = []

    for i in range(major_seg):
        u = i / major_seg
        theta = u * 2.0 * math.pi
        ct, st = math.cos(theta), math.sin(theta)
        for j in range(minor_seg):
            v = j / minor_seg
            phi = v * 2.0 * math.pi
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_r + minor_r * cp
            verts.append((r * ct, minor_r * sp, r * st))
            uvs.append((u, v))

    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            a = i * minor_seg + j
            b = ni * minor_seg + j
            c = ni * minor_seg + nj
            d = i * minor_seg + nj
            tris.append((a, b, c))
            tris.append((a, c, d))

    return verts, uvs, tris


def write_obj(path: pathlib.Path, verts: List[Vec3], uvs: List[Vec2], tris: List[Tri]) -> None:
    with path.open("w", encoding="ascii") as f:
        f.write(f"# ratshade synthetic OBJ: verts={len(verts)} tris={len(tris)}\n")
        for x, y, z in verts:
            f.write(f"v {x:.6f} {y:.6f} {z:.6f}\n")
        for u, v in uvs:
            f.write(f"vt {u:.6f} {v:.6f}\n")
        for a, b, c in tris:
            f.write(f"f {a + 1}/{a + 1} {b + 1}/{b + 1} {c + 1}/{c + 1}\n")


def write_ply_ascii(path: pathlib.Path, verts: List[Vec3], uvs: List[Vec2], tris: List[Tri]) -> None:
    with path.open("w", encoding="ascii") as f:
        f.write("ply\n")
        f.write("format ascii 1.0\n")
        f.write("comment ratshade synthetic ASCII PLY\n")
        f.write(f"element vertex {len(verts)}\n")
        f.write("property float x\nproperty float y\nproperty float z\n")
        f.write("property float s\nproperty float t\n")
        f.write(f"element face {len(tris)}\n")
        f.write("property list uchar int vertex_indices\n")
        f.write("end_header\n")
        for (x, y, z), (u, v) in zip(verts, uvs):
            f.write(f"{x:.6f} {y:.6f} {z:.6f} {u:.6f} {v:.6f}\n")
        for a, b, c in tris:
            f.write(f"3 {a} {b} {c}\n")


def write_ply_binary_le(path: pathlib.Path, verts: List[Vec3], uvs: List[Vec2], tris: List[Tri]) -> None:
    header = (
        "ply\n"
        "format binary_little_endian 1.0\n"
        "comment ratshade synthetic binary LE PLY\n"
        f"element vertex {len(verts)}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "property float s\nproperty float t\n"
        f"element face {len(tris)}\n"
        "property list uchar int vertex_indices\n"
        "end_header\n"
    ).encode("ascii")
    with path.open("wb") as f:
        f.write(header)
        v_pack = struct.Struct("<5f").pack
        for (x, y, z), (u, v) in zip(verts, uvs):
            f.write(v_pack(x, y, z, u, v))
        f_pack = struct.Struct("<B3i").pack
        for a, b, c in tris:
            f.write(f_pack(3, a, b, c))


def write_malformed(path: pathlib.Path, fmt: str) -> None:
    if fmt == "obj":
        content = (
            "# adversarial malformed OBJ for safety & totality testing\n"
            "v 0.0 0.0 0.0\n"
            "v nan inf -inf\n"
            "v 1.0\n"
            "vt 0.5\n"
            "f 1 2 999999\n"
            "f -999999 0 1\n"
            "f 1/1/1 2//2 3/abc/4\n"
            "f 1 1 1\n"
            "f 1 2\n"
            "v 1e39 -1e39 0.0\n"
        )
        path.write_text(content, encoding="utf-8")
    elif fmt == "ply-ascii":
        content = (
            "ply\n"
            "format ascii 1.0\n"
            "element vertex 5\n"
            "property float x\nproperty float y\nproperty float z\n"
            "element face 3\n"
            "property list uchar int vertex_indices\n"
            "end_header\n"
            "0 0 0\n"
            "1 nan 2\n"
            "3 0 99999 1\n"
            "255 0 1\n"
        )
        path.write_text(content, encoding="utf-8")
    else:
        header = (
            "ply\n"
            "format binary_little_endian 1.0\n"
            "element vertex 1000\n"
            "property float x\nproperty float y\nproperty float z\n"
            "element face 500\n"
            "property list uchar int vertex_indices\n"
            "end_header\n"
        ).encode("ascii")
        path.write_bytes(header + b"\x00\x01\x02\xff" * 4)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--shape", choices=["cube", "icosphere", "torus"], default="torus")
    p.add_argument("--format", dest="fmt", choices=["obj", "ply-ascii", "ply-bin"], default="obj")
    p.add_argument("--triangles", type=int, default=1000, help="Target triangle count (for icosphere/torus)")
    p.add_argument("--malformed", action="store_true", help="Emit an adversarial malformed mesh instead")
    p.add_argument("--out", type=pathlib.Path, required=True)
    return p.parse_args()


def main() -> int:
    args = parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.malformed:
        write_malformed(args.out, args.fmt)
        print(f"wrote malformed {args.fmt}: {args.out} ({args.out.stat().st_size} bytes)")
        return 0

    if args.shape == "cube":
        verts, uvs, tris = make_cube()
    elif args.shape == "icosphere":
        verts, uvs, tris = make_icosphere(args.triangles)
    else:
        verts, uvs, tris = make_torus(args.triangles)

    if args.fmt == "obj":
        write_obj(args.out, verts, uvs, tris)
    elif args.fmt == "ply-ascii":
        write_ply_ascii(args.out, verts, uvs, tris)
    else:
        write_ply_binary_le(args.out, verts, uvs, tris)

    print(
        f"wrote {args.shape} ({args.fmt}): {args.out} "
        f"verts={len(verts)} tris={len(tris)} bytes={args.out.stat().st_size}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
