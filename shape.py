"""Step 1 - Shape -> hollow brick shell.

The 3D file is replaced (for the 2D version) by a hand-defined cross-section:
two functions giving the left edge x_L(z) and right edge x_R(z) of the shape.

Units: all positions are stored as integer millimetres (mm) so that
"do these two bricks touch?" is an exact comparison, not a float guess.
Physics converts to metres (m).

Hollow: only the outer shell is built - one brick per wall per layer,
no floor, no interior.

Fixed brick size (your note: "don't change state of dx"): every brick is
w x h. Curves are followed by OFFSETTING each layer's brick sideways
(the staircase / corbel from your sketch), never by resizing bricks.
"""
import math

# Brick size (mm)
BRICK_W = 200   # dx: brick width along x
BRICK_H = 100   # layer height along z


class Brick:
    def __init__(self, bid, x, z, row, kind="structure", w=BRICK_W, h=BRICK_H):
        self.id = bid      # unique id
        self.x = x         # left edge, mm
        self.z = z         # bottom edge, mm
        self.row = row     # layer index (0 = ground layer)
        self.w = w         # width, mm
        self.h = h         # height, mm
        self.kind = kind   # "structure" or "pillar"

    def to_dict(self):
        return {"id": self.id, "x": self.x, "z": self.z, "row": self.row,
                "w": self.w, "h": self.h, "kind": self.kind}


# ---------------- hand-defined test shapes (edges in mm) ----------------

def sail_shape(z, H=3000):
    """Like the hand sketch: right side vertical, left side curves inward."""
    x_left = 1200 * (z / H) ** 2
    x_right = 1600
    return x_left, x_right


def pointed_arch_shape(z, H=3000):
    """Symmetric version: both sides curve inward and meet at the top."""
    centre, half_base = 1000, 600
    half = half_base * (1 - (z / H) ** 1.5)
    return centre - half, centre + half


def a_frame_shape(z, H=3000):
    """Straight sides leaning in: half-width shrinks linearly 700 -> 200 mm."""
    centre, half_base, half_top = 1000, 700, 200
    half = half_base - (half_base - half_top) * z / H
    return centre - half, centre + half


def bullet_shape(z, H=3500):
    """Vertical walls up to 2000 mm, then curving shut (rocket nose)."""
    centre, half_base, z_start = 1000, 600, 2000
    if z <= z_start:
        half = half_base
    else:
        half = half_base * (1 - ((z - z_start) / (H - z_start)) ** 2)
    return centre - half, centre + half


def tall_arch_shape(z, H=4000):
    """Wider, taller arch: 1600 mm base, 4 m high."""
    centre, half_base = 1000, 800
    half = half_base * (1 - (z / H) ** 2)
    return centre - half, centre + half


# name -> (edge function, height H in mm)
SHAPES = {
    "sail": (sail_shape, 3000),
    "pointed_arch": (pointed_arch_shape, 3000),
    "a_frame": (a_frame_shape, 3000),
    "bullet": (bullet_shape, 3500),
    "tall_arch": (tall_arch_shape, 4000),
}


def voxelise(shape_fn, H=3000):
    """Turn the shape into rows of shell bricks.

    For each layer, the edges are read at the layer's mid-height z_mid:
      width >= 2.5w -> two bricks: left wall at x_L, right wall at x_R - w
      2w <= width < 2.5w -> closure: the two bricks meet (touch) at the centre
      w <= width < 2w -> one cap brick centred between the edges
      width < w    -> shape has ended
    """
    rows, next_id = [], 0
    for r in range(H // BRICK_H):
        z = r * BRICK_H
        z_mid = z + BRICK_H / 2
        x_left, x_right = shape_fn(z_mid, H)
        x_left, x_right = round(x_left), round(x_right)
        width = x_right - x_left
        if width >= 2 * BRICK_W + BRICK_W // 2:
            xs = [x_left, x_right - BRICK_W]
        elif width >= 2 * BRICK_W:
            # closure rule: gap < half a brick -> walls meet at the centre
            mid = round((x_left + x_right) / 2)
            xs = [mid - BRICK_W, mid]
        elif width >= BRICK_W:
            xs = [round((x_left + x_right) / 2 - BRICK_W / 2)]
        else:
            break
        row = []
        for x in xs:
            row.append(Brick(f"S{next_id}", x, z, r))
            next_id += 1
        rows.append(row)
    return rows
