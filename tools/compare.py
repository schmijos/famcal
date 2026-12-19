"""Contrast (paper minus ink) per Monday chip row and the sidebar, before vs after, from straightened photos."""

import sys

import cv2

sys.path.insert(0, "src")
from famcal.render import cell_box  # noqa: E402


def mean(image, box):
    x0, y0, x1, y1 = box
    return float(image[y0:y1, x0:x1].mean())


def regions():
    for row in range(5):
        x0, y0, x1, y1 = cell_box(row * 7)
        yield f"row {row + 1} Mon", (x0 + 4, y0 + 21, x0 + 40, y0 + 31), (x0 + 10, y1 - 25, x1 - 10, y1 - 8)
    yield "Heute", (4, 60, 40, 70), (60, 120, 150, 170)


before, after = (cv2.imread(path) for path in sys.argv[1:3])
for name, ink, paper in regions():
    contrast_before = mean(before, paper) - mean(before, ink)
    contrast_after = mean(after, paper) - mean(after, ink)
    print(f"{name:10} contrast {contrast_before:5.0f} → {contrast_after:5.0f}")
