import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adamsl.sphere import cube_cell


def cell_index(u, n):
    return min(max(int(math.floor((u + 1.0) * n * 0.5)), 0), n - 1)


def reference_cell(x, y, z, n=8):
    """Same cube-face construction as helium/amem/sphere.amni cell()."""
    ax, ay, az = abs(x), abs(y), abs(z)
    if ax >= ay and ax >= az:
        face, u, v = (0 if x >= 0 else 1), y / ax, z / ax
    elif ay >= az:
        face, u, v = (2 if y >= 0 else 3), x / ay, z / ay
    else:
        face, u, v = (4 if z >= 0 else 5), x / az, y / az
    return face * n * n + cell_index(u, n) * n + cell_index(v, n)


def test_cube_cell_matches_sphere_amni_construction():
    samples = [
        (1.0, 0.0, 0.0),
        (-0.2, 0.9, 0.1),
        (0.1, -0.8, 0.3),
        (0.0, 0.1, 0.99),
        (0.3, 0.3, -0.9),
    ]
    for xyz in samples:
        for n in (8, 64, 1024):
            assert cube_cell(*xyz, n) == reference_cell(*xyz, n)
