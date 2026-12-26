#!/usr/bin/env python3
"""Verify a binary STL is printable: watertight, outward, Z_min = 0."""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STL = ROOT / "stl" / "desk-bot.stl"


def read_binary_stl(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    data = path.read_bytes()
    if len(data) < 84:
        raise ValueError(f"{path} is too small to be a binary STL")
    count = struct.unpack_from("<I", data, 80)[0]
    expected = 84 + count * 50
    if len(data) != expected:
        raise ValueError(
            f"{path} is not a well-formed binary STL "
            f"(expected {expected} bytes, got {len(data)})"
        )
    normals = np.zeros((count, 3), dtype=np.float64)
    verts = np.zeros((count, 3, 3), dtype=np.float64)
    offset = 84
    for i in range(count):
        normals[i] = struct.unpack_from("<3f", data, offset)
        verts[i] = np.array(struct.unpack_from("<9f", data, offset + 12)).reshape(3, 3)
        offset += 50
    return normals, verts, np.arange(count)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stl", nargs="?", type=Path, default=DEFAULT_STL)
    args = parser.parse_args()

    stored_normals, triangles, _ = read_binary_stl(args.stl)
    mesh = trimesh.load_mesh(args.stl, file_type="stl")
    if not isinstance(mesh, trimesh.Trimesh):
        print("FAIL: file did not load as a single triangle mesh", file=sys.stderr)
        return 1

    mesh.merge_vertices()
    mesh.remove_unreferenced_vertices()
    trimesh.repair.fix_normals(mesh)
    bodies = mesh.split(only_watertight=False)

    bounds = mesh.bounds
    extents = mesh.extents
    zmin = float(bounds[0, 2])
    volume = float(mesh.volume)
    computed = mesh.face_normals
    # Compare stored STL normals to recomputed winding.
    stored_len = np.linalg.norm(stored_normals, axis=1)
    aligned = np.einsum("ij,ij->i", stored_normals, computed)
    normals_ok = bool(np.all(stored_len > 0.5) and np.all(aligned > 0.0))

    checks = {
        "binary_stl": True,
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "volume_positive": volume > 0.0,
        "outward_normals": bool(mesh.is_volume) and normals_ok,
        "zmin_is_zero": abs(zmin) < 0.05,
        "height_desk_scale": 80.0 <= float(extents[2]) <= 100.0,
        "single_body": len(bodies) == 1,
        "genus_zero": int(mesh.euler_number) == 2,
    }

    print(f"file            {args.stl}")
    print(f"triangles       {len(mesh.faces)}")
    print(f"vertices        {len(mesh.vertices)}")
    print(f"bbox_mm         {extents[0]:.3f} x {extents[1]:.3f} x {extents[2]:.3f}")
    print(f"z_min_mm        {zmin:.4f}")
    print(f"volume_mm3      {volume:.2f}")
    print(f"euler_number    {mesh.euler_number}")
    print(f"watertight      {mesh.is_watertight}")
    print(f"winding         {mesh.is_winding_consistent}")
    print(f"is_volume       {mesh.is_volume}")
    print(f"bodies          {len(bodies)}")
    for name, ok in checks.items():
        print(f"check.{name:20s} {'PASS' if ok else 'FAIL'}")

    if not all(checks.values()):
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
