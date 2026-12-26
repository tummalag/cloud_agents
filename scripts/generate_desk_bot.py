#!/usr/bin/env python3
"""Generate a desk-sized, FDM-printable robot figurine.

The repo previously had no 3D-print assets, so this script establishes the
layout used by the desk bot:

    stl/desk-bot.stl
    stl/desk-bot-preview.png
    scripts/generate_desk_bot.py
    scripts/verify_stl.py

Units are millimetres. Z is up, +Y is the front of the bot, and the model
is translated so the soles sit on Z = 0.

Print notes (PLA, 0.4 mm nozzle, 0.2 mm layers):
    * One solid piece, support-free if printed standing on the feet.
    * Overhangs kept at or under 45 degrees from vertical, except the
      first-layer soles which rest on the bed.
    * Minimum feature size is about 1.6 mm (antenna stem, pupils, heart).
"""

from __future__ import annotations

import argparse
import math
import struct
from pathlib import Path

import manifold3d as mf
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
STL_DIR = ROOT / "stl"
DEFAULT_STL = STL_DIR / "desk-bot.stl"
DEFAULT_PREVIEW = STL_DIR / "desk-bot-preview.png"

# Circular tessellation. 48 keeps curves smooth at desk scale without
# exploding triangle count.
QUALITY = 48


def rounded_box(sx: float, sy: float, sz: float, radius: float) -> mf.Manifold:
    """Axis-aligned rounded box centered on the origin."""
    r = min(radius, sx / 2 - 0.05, sy / 2 - 0.05, sz / 2 - 0.05)
    hx, hy, hz = sx / 2 - r, sy / 2 - r, sz / 2 - r
    corners = []
    for x in (-hx, hx):
        for y in (-hy, hy):
            for z in (-hz, hz):
                corners.append(mf.Manifold.sphere(r, QUALITY).translate([x, y, z]))
    return mf.Manifold.batch_hull(corners)


def capsule(height: float, radius: float) -> mf.Manifold:
    """Vertical capsule centered on the origin, total height including caps."""
    shaft = max(height - 2 * radius, 0.2)
    body = mf.Manifold.cylinder(shaft, radius, radius, QUALITY, center=True)
    top = mf.Manifold.sphere(radius, QUALITY).translate([0, 0, shaft / 2])
    bot = mf.Manifold.sphere(radius, QUALITY).translate([0, 0, -shaft / 2])
    return body + top + bot


def heart_prism(width: float, thickness: float) -> mf.Manifold:
    """Small heart emblem extruded along +Y, sitting in the XZ plane."""
    r = width * 0.27
    left = mf.CrossSection.circle(r, QUALITY).translate([-r * 0.78, r * 0.38])
    right = mf.CrossSection.circle(r, QUALITY).translate([r * 0.78, r * 0.38])
    tip = mf.CrossSection.hull_points(
        [
            [-width * 0.50, r * 0.12],
            [width * 0.50, r * 0.12],
            [0.0, -width * 0.52],
        ]
    )
    heart_xy = left + right + tip
    # Extrude along Z, then rotate so the heart faces +Y and thickness is Y.
    solid = heart_xy.extrude(thickness)
    return solid.rotate([90, 0, 0])


def build_bot() -> mf.Manifold:
    parts: list[mf.Manifold] = []

    # --- Base and feet (flat soles on the bed) ---
    base = rounded_box(56.0, 40.0, 3.6, 6.0).translate([0, 0.4, 1.8])
    parts.append(base)

    for side in (-1.0, 1.0):
        boot = rounded_box(18.5, 23.0, 9.0, 3.4).translate([side * 12.0, 1.2, 7.6])
        toe = rounded_box(16.0, 10.0, 6.4, 2.8).translate([side * 12.0, 10.4, 6.4])
        parts.extend([boot, toe])

        leg = rounded_box(11.4, 11.4, 22.0, 3.4).translate([side * 11.2, 0.2, 21.0])
        parts.append(leg)

        knee = rounded_box(8.4, 4.2, 7.2, 1.8).translate([side * 11.2, 6.4, 22.2])
        parts.append(knee)

    # Solid hip block fills the gap between the legs so the pelvis is not a bridge.
    hips = rounded_box(20.5, 22.5, 30.0, 3.6).translate([0, 1.0, 17.4])
    pelvis = rounded_box(30.0, 18.5, 11.0, 4.2).translate([0, 0.0, 33.6])
    parts.extend([hips, pelvis])

    # --- Torso ---
    torso = rounded_box(34.0, 22.5, 27.0, 5.2).translate([0, 0.0, 50.0])
    parts.append(torso)

    chest = rounded_box(18.5, 3.0, 13.5, 1.3).translate([0, 11.4, 51.2])
    parts.append(chest)

    # Heart sits on the chest face: local Y runs from -thickness to 0.
    heart = heart_prism(10.4, 1.5).translate([0, 14.4, 51.3])
    parts.append(heart)

    # Side vents: shallow vertical slots, printable without supports.
    for side in (-1.0, 1.0):
        for i, z in enumerate((46.0, 50.0, 54.0)):
            vent = rounded_box(1.8, 8.0, 1.5, 0.5).translate([side * 16.6, 0.0, z])
            parts.append(vent)

    # --- Arms hang down and fuse to the torso (support-free) ---
    for side in (-1.0, 1.0):
        shoulder = rounded_box(10.4, 10.4, 10.4, 3.4).translate([side * 16.6, 0.4, 58.2])
        upper = rounded_box(8.8, 8.8, 18.5, 3.2).translate([side * 16.8, 0.6, 48.4])
        elbow = rounded_box(9.0, 9.0, 7.2, 2.8).translate([side * 16.8, 1.0, 39.2])
        forearm = rounded_box(8.4, 8.4, 13.5, 3.0).translate([side * 16.8, 1.4, 32.8])
        hand = rounded_box(9.2, 8.4, 8.6, 2.8).translate([side * 16.8, 2.2, 25.4])
        thumb = rounded_box(3.4, 5.2, 4.2, 1.4).translate([side * 13.6, 4.4, 26.2])
        parts.extend([shoulder, upper, elbow, forearm, hand, thumb])

    # --- Neck and head ---
    neck = mf.Manifold.cylinder(5.4, 6.4, 6.4, QUALITY, center=True).translate(
        [0, 0.0, 64.6]
    )
    parts.append(neck)

    head = rounded_box(30.0, 26.0, 23.0, 6.0).translate([0, 0.2, 76.6])
    # Recess a visor pocket so the face reads clearly on a single-color print.
    visor_pocket = rounded_box(23.2, 6.0, 12.0, 1.8).translate([0, 12.4, 77.6])
    # 45° roof so the visor recess does not start with a flat ceiling.
    roof_chamfer = (
        mf.Manifold.cube((24.0, 8.0, 8.0), center=True)
        .rotate([45, 0, 0])
        .translate([0, 14.6, 83.4])
    )
    head = head - visor_pocket - roof_chamfer
    parts.append(head)

    # Thick enough to reach the back of the visor pocket and fuse to the head.
    visor = rounded_box(21.6, 5.2, 10.4, 1.2).translate([0, 11.0, 77.6])
    parts.append(visor)

    for side in (-1.0, 1.0):
        eye = (
            mf.Manifold.cylinder(2.2, 3.5, 3.5, QUALITY, center=True)
            .rotate([90, 0, 0])
            .translate([side * 5.5, 13.8, 78.0])
        )
        pupil = (
            mf.Manifold.cylinder(1.5, 1.7, 1.7, QUALITY, center=True)
            .rotate([90, 0, 0])
            .translate([side * 5.5, 15.0, 78.0])
        )
        parts.extend([eye, pupil])

        ear = rounded_box(4.6, 8.4, 10.4, 2.0).translate([side * 15.2, 0.0, 78.0])
        parts.append(ear)

    smile = rounded_box(9.0, 2.0, 1.7, 0.7).translate([0, 13.3, 71.3])
    parts.append(smile)

    # Antenna: stem, 45° flare, then an upward taper so the tip needs no support.
    stem = mf.Manifold.cylinder(6.0, 1.9, 1.9, QUALITY, center=False).translate(
        [0, 0.2, 87.8]
    )
    flare = mf.Manifold.cylinder(3.0, 1.9, 3.1, QUALITY, center=False).translate(
        [0, 0.2, 93.8]
    )
    tip = mf.Manifold.cylinder(2.6, 3.1, 0.9, QUALITY, center=False).translate(
        [0, 0.2, 96.8]
    )
    parts.extend([stem, flare, tip])

    bot = parts[0]
    for part in parts[1:]:
        bot = bot + part

    bot = bot.remove_degenerates()
    bbox = bot.bounding_box()
    # Sit the soles on Z = 0 and center the footprint on XY.
    cx = 0.5 * (bbox[0] + bbox[3])
    cy = 0.5 * (bbox[1] + bbox[4])
    bot = bot.translate([-cx, -cy, -bbox[2]])
    return bot


def manifold_to_arrays(solid: mf.Manifold) -> tuple[np.ndarray, np.ndarray]:
    mesh = solid.to_mesh()
    verts = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    faces = np.asarray(mesh.tri_verts, dtype=np.int32)
    return verts, faces


def write_binary_stl(path: Path, verts: np.ndarray, faces: np.ndarray, name: str) -> None:
    """Write a binary STL with outward facet normals."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header = name.encode("ascii", "replace")[:80].ljust(80, b"\0")
    triangles = verts[faces]
    edge1 = triangles[:, 1] - triangles[:, 0]
    edge2 = triangles[:, 2] - triangles[:, 0]
    normals = np.cross(edge1, edge2)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    lengths = np.maximum(lengths, 1e-18)
    normals = normals / lengths

    with path.open("wb") as fh:
        fh.write(header)
        fh.write(struct.pack("<I", len(faces)))
        for normal, tri in zip(normals, triangles):
            fh.write(struct.pack("<3f", *normal.astype(np.float32)))
            fh.write(struct.pack("<9f", *tri.astype(np.float32).ravel()))
            fh.write(struct.pack("<H", 0))


def _look_at(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    forward = target - eye
    forward = forward / np.linalg.norm(forward)
    up = up / np.linalg.norm(up)
    right = np.cross(forward, up)
    right = right / np.linalg.norm(right)
    true_up = np.cross(right, forward)
    view = np.eye(4)
    view[0, :3] = right
    view[1, :3] = true_up
    view[2, :3] = -forward
    view[:3, 3] = -view[:3, :3] @ eye
    return view


def render_view(
    verts: np.ndarray,
    faces: np.ndarray,
    eye: np.ndarray,
    target: np.ndarray,
    width: int,
    height: int,
    bg: tuple[int, int, int] = (18, 22, 32),
) -> Image.Image:
    """Orthographic z-buffer render with Lambert shading."""
    view = _look_at(eye, target, np.array([0.0, 0.0, 1.0]))
    homo = np.c_[verts, np.ones(len(verts))]
    cam = (view @ homo.T).T[:, :3]

    mins = cam.min(axis=0)
    maxs = cam.max(axis=0)
    span = np.maximum(maxs[:2] - mins[:2], 1e-6)
    pad = 0.14
    scale = min(width * (1 - 2 * pad) / span[0], height * (1 - 2 * pad) / span[1])
    cx = 0.5 * (mins[0] + maxs[0])
    cy = 0.5 * (mins[1] + maxs[1])

    sx = (cam[:, 0] - cx) * scale + width / 2
    sy = height / 2 - (cam[:, 1] - cy) * scale
    # look_at stores camera Z as -forward, so nearer points have larger
    # cam_z. Flip the sign so a smaller depth is closer to the camera.
    sz = -cam[:, 2]

    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:] = bg
    zbuf = np.full((height, width), np.inf, dtype=np.float64)

    triangles = verts[faces]
    e1 = triangles[:, 1] - triangles[:, 0]
    e2 = triangles[:, 2] - triangles[:, 0]
    normals = np.cross(e1, e2)
    nlen = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = normals / np.maximum(nlen, 1e-18)

    light = np.array([0.42, 0.62, 0.66])
    light = light / np.linalg.norm(light)
    fill = np.array([-0.55, 0.20, 0.28])
    fill = fill / np.linalg.norm(fill)

    base_color = np.array([86.0, 196.0, 214.0])
    shadow_color = np.array([28.0, 62.0, 78.0])

    # Painter order is unnecessary with a z-buffer, but drawing large faces
    # first is not required either. Iterate all triangles.
    for i, face in enumerate(faces):
        pts = np.stack(
            [
                [sx[face[0]], sy[face[0]], sz[face[0]]],
                [sx[face[1]], sy[face[1]], sz[face[1]]],
                [sx[face[2]], sy[face[2]], sz[face[2]]],
            ]
        )
        minx = max(int(math.floor(pts[:, 0].min())), 0)
        maxx = min(int(math.ceil(pts[:, 0].max())), width - 1)
        miny = max(int(math.floor(pts[:, 1].min())), 0)
        maxy = min(int(math.ceil(pts[:, 1].max())), height - 1)
        if minx > maxx or miny > maxy:
            continue

        x0, y0 = pts[0, 0], pts[0, 1]
        x1, y1 = pts[1, 0], pts[1, 1]
        x2, y2 = pts[2, 0], pts[2, 1]
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-9:
            continue

        ndotl = float(np.clip(np.dot(normals[i], light), 0.0, 1.0))
        ndotf = float(np.clip(np.dot(normals[i], fill), 0.0, 1.0))
        shade = 0.22 + 0.62 * ndotl + 0.16 * ndotf
        color = shadow_color * (1 - shade) + base_color * shade
        # Cool rim on upward faces so the silhouette reads clearly.
        if normals[i, 2] > 0.65:
            color = color * 0.82 + np.array([210.0, 236.0, 242.0]) * 0.18
        rgb = np.clip(color, 0, 255).astype(np.uint8)

        xs = np.arange(minx, maxx + 1)
        ys = np.arange(miny, maxy + 1)
        grid_x, grid_y = np.meshgrid(xs + 0.5, ys + 0.5)
        w0 = ((y1 - y2) * (grid_x - x2) + (x2 - x1) * (grid_y - y2)) / denom
        w1 = ((y2 - y0) * (grid_x - x2) + (x0 - x2) * (grid_y - y2)) / denom
        w2 = 1.0 - w0 - w1
        mask = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5)
        if not np.any(mask):
            continue
        depth = w0 * pts[0, 2] + w1 * pts[1, 2] + w2 * pts[2, 2]
        region = zbuf[miny : maxy + 1, minx : maxx + 1]
        closer = mask & (depth < region)
        region[closer] = depth[closer]
        tile = img[miny : maxy + 1, minx : maxx + 1]
        tile[closer] = rgb

    return Image.fromarray(img, mode="RGB")


def compose_preview(
    verts: np.ndarray,
    faces: np.ndarray,
    bbox: tuple[float, float, float, float, float, float],
    path: Path,
) -> None:
    target = np.array(
        [
            0.5 * (bbox[0] + bbox[3]),
            0.5 * (bbox[1] + bbox[4]),
            0.5 * (bbox[2] + bbox[5]),
        ]
    )
    dist = 180.0
    front = render_view(
        verts,
        faces,
        eye=target + np.array([0.0, dist, 8.0]),
        target=target,
        width=720,
        height=860,
    )
    iso = render_view(
        verts,
        faces,
        eye=target + np.array([dist * 0.72, dist * 0.78, dist * 0.42]),
        target=target,
        width=720,
        height=860,
    )

    canvas = Image.new("RGB", (1520, 980), (12, 14, 22))
    canvas.paste(front, (30, 90))
    canvas.paste(iso, (770, 90))
    draw = ImageDraw.Draw(canvas)
    try:
        font_title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28
        )
        font_label = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20
        )
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16
        )
    except OSError:
        font_title = font_label = font_small = ImageFont.load_default()

    dx = bbox[3] - bbox[0]
    dy = bbox[4] - bbox[1]
    dz = bbox[5] - bbox[2]
    draw.text((30, 24), "Desk Bot  ·  FDM printable figurine", fill=(230, 240, 246), font=font_title)
    draw.text((30, 58), "Front", fill=(140, 210, 224), font=font_label)
    draw.text((770, 58), "3/4 isometric", fill=(140, 210, 224), font=font_label)
    caption = (
        f"{dx:.1f} × {dy:.1f} × {dz:.1f} mm    "
        f"Z min = {bbox[2]:.2f} mm    PLA, support-free standing print"
    )
    draw.text((30, 948), caption, fill=(168, 180, 196), font=font_small)
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path, format="PNG")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stl", type=Path, default=DEFAULT_STL)
    parser.add_argument("--preview", type=Path, default=DEFAULT_PREVIEW)
    args = parser.parse_args()

    solid = build_bot()
    if solid.status() != mf.Error.NoError and str(solid.status()) != "No error":
        raise RuntimeError(f"Manifold construction failed: {solid.status()}")

    verts, faces = manifold_to_arrays(solid)
    write_binary_stl(args.stl, verts, faces, "desk-bot")
    bbox = solid.bounding_box()
    compose_preview(verts, faces, bbox, args.preview)

    print(f"Wrote {args.stl}")
    print(f"Wrote {args.preview}")
    print(
        "bbox_mm "
        f"x={bbox[3] - bbox[0]:.3f} "
        f"y={bbox[4] - bbox[1]:.3f} "
        f"z={bbox[5] - bbox[2]:.3f} "
        f"zmin={bbox[2]:.4f}"
    )
    print(f"triangles {len(faces)}  volume_mm3 {solid.volume():.2f}")


if __name__ == "__main__":
    main()
