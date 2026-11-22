#!/usr/bin/env python3
"""Generate exact-dimension Duplo-compatible STL meshes and matte bin stickers.

Dimensions strictly follow the competition rules (双臂协同分拣搬运赛·视觉分拣线):
  - Small blocks (Duplo-compatible large bricks, 16 mm stud pitch, 32 mm min width, <= 65 mm max extent):
      * square_2x2.stl    : 32.0 x 32.0 x 19.2 mm body + 2x2 hollow studs (H 4.5 mm) -> 32.0 x 32.0 x 23.7 mm
      * rectangle_2x4.stl : 64.0 x 32.0 x 19.2 mm body + 4x2 hollow studs (H 4.5 mm) -> 64.0 x 32.0 x 23.7 mm
      * cylinder_2x2.stl  : Ø32.0 x 38.4 mm body       + 2x2 hollow studs (H 4.5 mm) -> Ø32.0 x 42.9 mm
  - Matte inner-bottom bin stickers (80 x 90 mm white matte sheet, 5 px/mm, centered in 94 x 154 mm bin floor):
      * color_{red,yellow,blue}.png : 50 x 50 mm solid square
      * shape_square.png            : 50 x 50 mm matte gray square
      * shape_rectangle.png         : 40 (X) x 70 (Y) mm matte gray rectangle (70 mm long edge parallel to bin Y axis)
      * shape_circle.png            : Ø50 mm matte gray circle
      * slot_marker.png             : 22 x 22 mm amber slot corner marker
"""
from __future__ import annotations

import math
from pathlib import Path
import struct
import zlib

REPO_ROOT = Path(__file__).resolve().parents[1]
MESH_DIR = REPO_ROOT / "assets/meshes"
STICKER_DIR = REPO_ROOT / "assets/stickers"

# Duplo-compatible parameters (in meters)
STUD_PITCH = 0.016
STUD_OUTER_R = 0.0046   # Ø9.2 mm (fits cleanly inside Ø32.0 mm 2x2 round brick with zero overhang)
STUD_INNER_R = 0.0032   # Ø6.4 mm hollow bore
STUD_HEIGHT = 0.0045
BRICK_BODY_H = 0.0192   # standard Duplo thick brick body height
CYL_BODY_H = 0.0384     # 2x standard brick body height for 2x2 round brick


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _normal(a, b, c) -> tuple[float, float, float]:
    n = _cross(_sub(b, a), _sub(c, a))
    L = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
    return (n[0] / L, n[1] / L, n[2] / L) if L > 1e-15 else (0.0, 0.0, 1.0)


def _add_quad(tris: list, p0, p1, p2, p3) -> None:
    tris.append((p0, p1, p2))
    tris.append((p0, p2, p3))


def _add_box(tris: list, cx: float, cy: float, z0: float, z1: float, sx: float, sy: float) -> None:
    x0, x1 = cx - sx / 2.0, cx + sx / 2.0
    y0, y1 = cy - sy / 2.0, cy + sy / 2.0
    # Bottom (-Z)
    _add_quad(tris, (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0))
    # Top (+Z)
    _add_quad(tris, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
    # Front (-Y)
    _add_quad(tris, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
    # Back (+Y)
    _add_quad(tris, (x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1))
    # Left (-X)
    _add_quad(tris, (x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))
    # Right (+X)
    _add_quad(tris, (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))


def _add_solid_cylinder(tris: list, cx: float, cy: float, z0: float, z1: float, radius: float, segs: int = 48) -> None:
    bot_c = (cx, cy, z0)
    top_c = (cx, cy, z1)
    ring_b = []
    ring_t = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        x = cx + radius * math.cos(a)
        y = cy + radius * math.sin(a)
        ring_b.append((x, y, z0))
        ring_t.append((x, y, z1))
    for i in range(segs):
        j = (i + 1) % segs
        # Bottom (-Z): clockwise from +Z
        tris.append((bot_c, ring_b[j], ring_b[i]))
        # Top (+Z): counter-clockwise from +Z
        tris.append((top_c, ring_t[i], ring_t[j]))
        # Outer wall
        _add_quad(tris, ring_b[i], ring_b[j], ring_t[j], ring_t[i])


def _add_hollow_stud(
    tris: list,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    r_out: float = STUD_OUTER_R,
    r_in: float = STUD_INNER_R,
    segs: int = 32,
) -> None:
    """Add a Duplo-style hollow cylindrical stud resting at z0 and rising to z1."""
    ob, ot, ib, it = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ob.append((cx + r_out * ca, cy + r_out * sa, z0))
        ot.append((cx + r_out * ca, cy + r_out * sa, z1))
        ib.append((cx + r_in * ca, cy + r_in * sa, z0))
        it.append((cx + r_in * ca, cy + r_in * sa, z1))
    inner_floor_c = (cx, cy, z0)
    for i in range(segs):
        j = (i + 1) % segs
        # Outer wall (outward)
        _add_quad(tris, ob[i], ob[j], ot[j], ot[i])
        # Inner bore wall (inward toward center)
        _add_quad(tris, ib[j], ib[i], it[i], it[j])
        # Top annular rim (+Z)
        _add_quad(tris, ot[i], ot[j], it[j], it[i])
        # Bottom cap of outer ring (-Z, closes stud cleanly as watertight sub-solid)
        _add_quad(tris, ob[j], ob[i], ib[i], ib[j])
        # Inner bore bottom disc (+Z)
        tris.append((inner_floor_c, ib[i], ib[j]))


def _center_z(tris: list) -> list:
    zs = [p[2] for tri in tris for p in tri]
    zc = 0.5 * (min(zs) + max(zs))
    return [((a[0], a[1], a[2] - zc), (b[0], b[1], b[2] - zc), (c[0], c[1], c[2] - zc)) for a, b, c in tris]


def _write_binary_stl(path: Path, tris: list, label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = label.encode("ascii", errors="ignore")[:80].ljust(80, b"\x00")
    buf = bytearray()
    buf.extend(header)
    buf.extend(struct.pack("<I", len(tris)))
    for a, b, c in tris:
        n = _normal(a, b, c)
        buf.extend(struct.pack("<12fH", *n, *a, *b, *c, 0))
    path.write_bytes(buf)


def build_duplo_brick_stl(path: Path, nx: int, ny: int, body_h: float = BRICK_BODY_H) -> tuple[float, float, float]:
    sx = nx * STUD_PITCH
    sy = ny * STUD_PITCH
    tris: list = []
    _add_box(tris, 0.0, 0.0, 0.0, body_h, sx, sy)
    for ix in range(nx):
        for iy in range(ny):
            cx = -sx / 2.0 + (ix + 0.5) * STUD_PITCH
            cy = -sy / 2.0 + (iy + 0.5) * STUD_PITCH
            _add_hollow_stud(tris, cx, cy, body_h, body_h + STUD_HEIGHT)
    tris = _center_z(tris)
    _write_binary_stl(path, tris, f"Duplo {nx}x{ny} standard brick")
    return (sx, sy, body_h + STUD_HEIGHT)


def build_duplo_cylinder_stl(path: Path, diameter: float = 0.032, body_h: float = CYL_BODY_H) -> tuple[float, float, float]:
    tris: list = []
    _add_solid_cylinder(tris, 0.0, 0.0, 0.0, body_h, diameter / 2.0, segs=64)
    for sx in (-STUD_PITCH / 2.0, STUD_PITCH / 2.0):
        for sy in (-STUD_PITCH / 2.0, STUD_PITCH / 2.0):
            _add_hollow_stud(tris, sx, sy, body_h, body_h + STUD_HEIGHT)
    tris = _center_z(tris)
    _write_binary_stl(path, tris, "Duplo 2x2 standard round cylinder brick")
    return (diameter, diameter, body_h + STUD_HEIGHT)


def _write_png_rgb(path: Path, width: int, height: int, rgb_bytes: bytes) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    rows = bytearray()
    stride = width * 3
    for y in range(height):
        rows.append(0)
        rows.extend(rgb_bytes[y * stride : (y + 1) * stride])

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _render_sticker(
    path: Path,
    sheet_mm: tuple[float, float],
    shape: str,
    size_mm: tuple[float, float],
    fg_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int] = (244, 245, 246),
    px_per_mm: int = 5,
) -> None:
    """Render exact millimeter-scale matte sticker PNG (W corresponds to X, H corresponds to Y)."""
    W = int(round(sheet_mm[0] * px_per_mm))
    H = int(round(sheet_mm[1] * px_per_mm))
    cx, cy = W / 2.0, H / 2.0
    hx = size_mm[0] * px_per_mm / 2.0
    hy = size_mm[1] * px_per_mm / 2.0
    r2 = hx * hx
    buf = bytearray(W * H * 3)
    for y in range(H):
        dy = y + 0.5 - cy
        row_off = y * W * 3
        for x in range(W):
            dx = x + 0.5 - cx
            if shape == "circle":
                inside = (dx * dx + dy * dy) <= r2
            else:
                inside = (abs(dx) <= hx) and (abs(dy) <= hy)
            rgb = fg_rgb if inside else bg_rgb
            off = row_off + x * 3
            buf[off] = rgb[0]
            buf[off + 1] = rgb[1]
            buf[off + 2] = rgb[2]
    _write_png_rgb(path, W, H, bytes(buf))


def main() -> None:
    s_sq = build_duplo_brick_stl(MESH_DIR / "square_2x2.stl", 2, 2, BRICK_BODY_H)
    s_rc = build_duplo_brick_stl(MESH_DIR / "rectangle_2x4.stl", 4, 2, BRICK_BODY_H)
    s_cy = build_duplo_cylinder_stl(MESH_DIR / "cylinder_2x2.stl", 0.032, CYL_BODY_H)
    print(f"Generated STLs (m): square={s_sq}, rectangle={s_rc}, cylinder={s_cy}")

    # 80 x 90 mm matte white sticker sheet centered on bin inner bottom (94 x 154 mm, long axis = Y)
    sheet = (80.0, 90.0)
    gray = (102, 106, 112)
    _render_sticker(STICKER_DIR / "color_red.png", sheet, "rect", (50.0, 50.0), (205, 34, 28))
    _render_sticker(STICKER_DIR / "color_yellow.png", sheet, "rect", (50.0, 50.0), (242, 186, 18))
    _render_sticker(STICKER_DIR / "color_blue.png", sheet, "rect", (50.0, 50.0), (28, 78, 204))
    _render_sticker(STICKER_DIR / "shape_square.png", sheet, "rect", (50.0, 50.0), gray)
    # 40 mm (X) x 70 mm (Y): 70 mm long edge is strictly parallel to the bin's 160 mm Y-axis long edge
    _render_sticker(STICKER_DIR / "shape_rectangle.png", sheet, "rect", (40.0, 70.0), gray)
    _render_sticker(STICKER_DIR / "shape_circle.png", sheet, "circle", (50.0, 50.0), gray)
    _render_sticker(STICKER_DIR / "slot_marker.png", (22.0, 22.0), "rect", (14.0, 14.0), (204, 134, 28), bg_rgb=(246, 246, 246), px_per_mm=6)
    print(f"Generated exact-scale matte stickers in {STICKER_DIR}")


if __name__ == "__main__":
    main()
