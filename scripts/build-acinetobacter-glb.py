#!/usr/bin/env python3
"""Build an original Acinetobacter-like coccobacillus GLB (CC0 1.0).

Stylized teaching mesh: short plump rod, no flagellum, sparse pili.
Not a cryo-EM reconstruction.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "models" / "acinetobacter-baumannii.glb"


class RNG:
    def __init__(self, seed: int = 0xAC1BE70B) -> None:
        self.t = seed & 0xFFFFFFFF

    def random(self) -> float:
        self.t = (self.t + 0x6D2B79F5) & 0xFFFFFFFF
        r = ((self.t ^ (self.t >> 15)) * (1 | self.t)) & 0xFFFFFFFF
        r ^= (r + (((r ^ (r >> 7)) * (61 | r)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((r ^ (r >> 14)) & 0xFFFFFFFF) / 4294967296.0


def capsule_mesh(radius: float, length: float, radial: int = 24, rings: int = 8):
    """Unit capsule along +Z, centered; returns positions, normals, indices."""
    positions: list[float] = []
    normals: list[float] = []
    indices: list[int] = []

    half = length * 0.5

    def add_vertex(x: float, y: float, z: float, nx: float, ny: float, nz: float) -> int:
        positions.extend((x, y, z))
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        normals.extend((nx / nlen, ny / nlen, nz / nlen))
        return len(positions) // 3 - 1

    # Body rings (cylinder)
    body_rows = []
    for i in range(rings + 1):
        z = -half + length * (i / rings)
        row = []
        for j in range(radial):
            ang = (j / radial) * math.tau
            x = math.cos(ang) * radius
            y = math.sin(ang) * radius
            # mild coccobacillus squash
            x *= 1.08
            y *= 0.92
            row.append(add_vertex(x, y, z, x, y, 0.0))
        body_rows.append(row)

    for i in range(rings):
        for j in range(radial):
            a = body_rows[i][j]
            b = body_rows[i][(j + 1) % radial]
            c = body_rows[i + 1][j]
            d = body_rows[i + 1][(j + 1) % radial]
            indices.extend((a, c, b, b, c, d))

    def hemisphere(sign: int):
        pole_z = sign * (half + radius)
        # squash applied to xy of poles too
        rows = []
        for i in range(1, rings + 1):
            phi = (i / rings) * (math.pi * 0.5)
            ring_r = math.sin(phi) * radius
            z = sign * (half + math.cos(phi) * radius)
            row = []
            for j in range(radial):
                ang = (j / radial) * math.tau
                x = math.cos(ang) * ring_r * 1.08
                y = math.sin(ang) * ring_r * 0.92
                nx = math.cos(ang) * math.sin(phi) / 1.08
                ny = math.sin(ang) * math.sin(phi) / 0.92
                nz = sign * math.cos(phi)
                row.append(add_vertex(x, y, z, nx, ny, nz))
            rows.append(row)

        # attach first hemisphere ring to body end
        body_row = body_rows[-1] if sign > 0 else body_rows[0]
        first = rows[0]
        for j in range(radial):
            a = body_row[j]
            b = body_row[(j + 1) % radial]
            c = first[j]
            d = first[(j + 1) % radial]
            if sign > 0:
                indices.extend((a, c, b, b, c, d))
            else:
                indices.extend((a, b, c, b, d, c))

        for i in range(len(rows) - 1):
            for j in range(radial):
                a = rows[i][j]
                b = rows[i][(j + 1) % radial]
                c = rows[i + 1][j]
                d = rows[i + 1][(j + 1) % radial]
                if sign > 0:
                    indices.extend((a, c, b, b, c, d))
                else:
                    indices.extend((a, b, c, b, d, c))

        pole = add_vertex(0.0, 0.0, pole_z * (1.0 if abs(pole_z) else 1.0), 0.0, 0.0, float(sign))
        # fix pole position with squash irrelevant at center
        last = rows[-1]
        for j in range(radial):
            a = last[j]
            b = last[(j + 1) % radial]
            if sign > 0:
                indices.extend((a, pole, b))
            else:
                indices.extend((a, b, pole))

    hemisphere(1)
    hemisphere(-1)
    return positions, normals, indices


def capsule_geometry(radius: float, cyl_len: float, radial: int = 10, rings: int = 4):
    """Smaller capsule for pili."""
    return capsule_mesh(radius, cyl_len, radial=radial, rings=rings)


def transform_mesh(positions, normals, matrix):
    """Apply 3x4 affine matrix (row-major 3x4) to positions; rotate normals."""
    out_p = []
    out_n = []
    r = matrix  # 3x4
    for i in range(0, len(positions), 3):
        x, y, z = positions[i], positions[i + 1], positions[i + 2]
        px = r[0][0] * x + r[0][1] * y + r[0][2] * z + r[0][3]
        py = r[1][0] * x + r[1][1] * y + r[1][2] * z + r[1][3]
        pz = r[2][0] * x + r[2][1] * y + r[2][2] * z + r[2][3]
        out_p.extend((px, py, pz))
        nx, ny, nz = normals[i], normals[i + 1], normals[i + 2]
        nnx = r[0][0] * nx + r[0][1] * ny + r[0][2] * nz
        nny = r[1][0] * nx + r[1][1] * ny + r[1][2] * nz
        nnz = r[2][0] * nx + r[2][1] * ny + r[2][2] * nz
        nlen = math.sqrt(nnx * nnx + nny * nny + nnz * nnz) or 1.0
        out_n.extend((nnx / nlen, nny / nlen, nnz / nlen))
    return out_p, out_n


def look_rotation(direction):
    """Return 3x3 basis with +Y along direction."""
    y = list(direction)
    ylen = math.sqrt(sum(v * v for v in y)) or 1.0
    y = [v / ylen for v in y]
    # choose up
    up = [0.0, 0.0, 1.0] if abs(y[2]) < 0.9 else [1.0, 0.0, 0.0]
    x = [
        up[1] * y[2] - up[2] * y[1],
        up[2] * y[0] - up[0] * y[2],
        up[0] * y[1] - up[1] * y[0],
    ]
    xlen = math.sqrt(sum(v * v for v in x)) or 1.0
    x = [v / xlen for v in x]
    z = [
        x[1] * y[2] - x[2] * y[1],
        x[2] * y[0] - x[0] * y[2],
        x[0] * y[1] - x[1] * y[0],
    ]
    # columns are x,y,z axes in world; matrix rows for transform
    return [
        [x[0], y[0], z[0]],
        [x[1], y[1], z[1]],
        [x[2], y[2], z[2]],
    ]


def merge_meshes(meshes):
    positions: list[float] = []
    normals: list[float] = []
    indices: list[int] = []
    base = 0
    for pos, norm, idx in meshes:
        positions.extend(pos)
        normals.extend(norm)
        indices.extend(i + base for i in idx)
        base += len(pos) // 3
    return positions, normals, indices


def build_model():
    rng = RNG()
    body_r = 0.42
    body_len = 0.55
    body = capsule_mesh(body_r, body_len, radial=28, rings=10)

    # Outer halo (slightly larger) — separate primitives via second mesh merged with same material? keep one mesh for simplicity.
    meshes = [body]

    # Pili
    pilus_template = capsule_geometry(0.018, 0.11, radial=6, rings=3)
    half = body_len * 0.5 + body_r * 0.55
    for _ in range(32):
        u = rng.random()
        v = rng.random()
        theta = u * math.tau
        z = (v * 2 - 1) * half * 0.85
        radial = body_r * 1.02
        x = math.cos(theta) * radial * 1.08
        y = math.sin(theta) * radial * 0.92
        outward = [x, y, z * 0.15]
        basis = look_rotation(outward)
        scale = 0.7 + rng.random() * 0.6
        # Capsule template along Z; rotate so +Y (look) — our capsule is along Z, reorient
        # Build matrix placing local +Z along outward, origin at surface
        # Use outward as +Z axis for the pilus capsule
        zaxis = outward
        zlen = math.sqrt(sum(v * v for v in zaxis)) or 1.0
        zaxis = [v / zlen for v in zaxis]
        up = [0.0, 1.0, 0.0] if abs(zaxis[1]) < 0.9 else [1.0, 0.0, 0.0]
        xaxis = [
            up[1] * zaxis[2] - up[2] * zaxis[1],
            up[2] * zaxis[0] - up[0] * zaxis[2],
            up[0] * zaxis[1] - up[1] * zaxis[0],
        ]
        xlen = math.sqrt(sum(v * v for v in xaxis)) or 1.0
        xaxis = [v / xlen for v in xaxis]
        yaxis = [
            zaxis[1] * xaxis[2] - zaxis[2] * xaxis[1],
            zaxis[2] * xaxis[0] - zaxis[0] * xaxis[2],
            zaxis[0] * xaxis[1] - zaxis[1] * xaxis[0],
        ]
        # Offset so capsule base sits near surface: move along zaxis by ~half pilus length
        offset = 0.09 * scale
        ox = x + zaxis[0] * offset
        oy = y + zaxis[1] * offset
        oz = z + zaxis[2] * offset
        matrix = [
            [xaxis[0] * scale, yaxis[0] * scale, zaxis[0] * scale, ox],
            [xaxis[1] * scale, yaxis[1] * scale, zaxis[1] * scale, oy],
            [xaxis[2] * scale, yaxis[2] * scale, zaxis[2] * scale, oz],
        ]
        p, n = transform_mesh(pilus_template[0], pilus_template[1], matrix)
        meshes.append((p, n, pilus_template[2]))

    positions, normals, indices = merge_meshes(meshes)

    # Center and normalize
    xs = positions[0::3]
    ys = positions[1::3]
    zs = positions[2::3]
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.5
    cz = (min(zs) + max(zs)) * 0.5
    sx = max(xs) - min(xs)
    sy = max(ys) - min(ys)
    sz = max(zs) - min(zs)
    scale = 1.6 / max(sx, sy, sz)
    for i in range(0, len(positions), 3):
        positions[i] = (positions[i] - cx) * scale
        positions[i + 1] = (positions[i + 1] - cy) * scale
        positions[i + 2] = (positions[i + 2] - cz) * scale

    return positions, normals, indices


def align4(n: int) -> int:
    return (4 - (n % 4)) % 4


def write_glb(path: Path, positions, normals, indices) -> int:
    pos_bytes = struct.pack(f"<{len(positions)}f", *positions)
    nor_bytes = struct.pack(f"<{len(normals)}f", *normals)
    # Use uint32 indices
    idx_bytes = struct.pack(f"<{len(indices)}I", *indices)

    # Layout: POSITION | NORMAL | INDICES
    pos_offset = 0
    nor_offset = len(pos_bytes)
    idx_offset = nor_offset + len(nor_bytes)
    bin_blob = pos_bytes + nor_bytes + idx_bytes
    bin_pad = align4(len(bin_blob))
    bin_blob = bin_blob + (b"\x00" * bin_pad)

    vcount = len(positions) // 3
    xs = positions[0::3]
    ys = positions[1::3]
    zs = positions[2::3]
    min_p = [min(xs), min(ys), min(zs)]
    max_p = [max(xs), max(ys), max(zs)]

    gltf = {
        "asset": {
            "version": "2.0",
            "generator": "piranfar.github.io/scripts/build-acinetobacter-glb.py",
            "copyright": "Original work dedicated to the public domain under CC0 1.0",
        },
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": [0]}],
        "nodes": [{"name": "AcinetobacterBaumanni", "mesh": 0}],
        "meshes": [
            {
                "name": "CellBody",
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1},
                        "indices": 2,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "materials": [
            {
                "name": "Membrane",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.078, 0.722, 0.651, 1.0],
                    "metallicFactor": 0.08,
                    "roughnessFactor": 0.42,
                },
                "emissiveFactor": [0.04, 0.14, 0.13],
                "doubleSided": True,
            }
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": vcount,
                "type": "VEC3",
                "max": max_p,
                "min": min_p,
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": vcount,
                "type": "VEC3",
            },
            {
                "bufferView": 2,
                "componentType": 5125,
                "count": len(indices),
                "type": "SCALAR",
            },
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_offset, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": nor_offset, "byteLength": len(nor_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": idx_offset, "byteLength": len(idx_bytes), "target": 34963},
        ],
        "buffers": [{"byteLength": len(bin_blob)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = align4(len(json_bytes))
    json_chunk = json_bytes + (b" " * json_pad)

    total = 12 + 8 + len(json_chunk) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total)
    json_header = struct.pack("<II", len(json_chunk), 0x4E4F534A)
    bin_header = struct.pack("<II", len(bin_blob), 0x004E4942)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + json_header + json_chunk + bin_header + bin_blob)
    return path.stat().st_size


def main() -> None:
    positions, normals, indices = build_model()
    size = write_glb(OUT, positions, normals, indices)
    print(f"Wrote {OUT} ({size} bytes, {len(indices) // 3} triangles)")


if __name__ == "__main__":
    main()
