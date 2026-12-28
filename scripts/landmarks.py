"""Ordered, visibility-aware screen annotations. Pixel origin is the top-left corner."""

import json
from math import atan2, degrees, isfinite
from pathlib import Path

import numpy as np


def read(path, size, fps):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if list(size) != data["size"] or abs(fps - data["fps"]) > 0.0001:
        raise ValueError("Landmark size and frame rate must match the comparison canvas.")
    indexed = {}
    last = -1
    for row in data["frames"]:
        f = row["f"]
        if type(f) is not int or f <= last:
            raise ValueError("Use increasing nonnegative integer landmark frames.")
        last = f
        points = row["points"]
        for name, p in points.items():
            if p is not None and (len(p) != 2 or not all(isfinite(x) for x in p)):
                raise ValueError(f"Invalid {name} point at {f}. Supply [x,y] or null for unknown.")
        indexed[f] = row
    return indexed


def vector(row, name, region=None):
    p = row.get("points", {}).get(name)
    if p is None:
        return None
    if region:
        x, y, w, h = region
        if not (x <= p[0] < x + w and y <= p[1] < y + h):
            return None
    return np.asarray(p, dtype=float)


def directed(left, right, last, roi=None):
    """Signed error, with endpoints identified by the annotator. No guessing through cuts or occlusion."""
    d = {
        "gripPx": None,
        "tipPx": None,
        "tipDx": None,
        "tipDy": None,
        "headingDeg": None,
        "lengthErrorPx": None,
        "tipTravelErrorPx": None,
        "tipAccelerationErrorPx": None,
    }
    pair = ([vector(row, "grip", roi), vector(row, "tip", roi)] for row in (left, right))
    (a, x), (b, y) = pair
    if a is not None and b is not None:
        d["gripPx"] = float(np.linalg.norm(b - a))
    if x is not None and y is not None:
        dx, dy = y - x
        d.update(tipPx=float(np.linalg.norm(y - x)), tipDx=float(dx), tipDy=float(dy))
        if last and last[-1]["tipPx"] is not None and not (left.get("cut") or right.get("cut")):
            prev = last[-1]
            delta = y - x - np.array([prev["tipDx"], prev["tipDy"]])
            d["tipTravelErrorPx"] = float(np.linalg.norm(delta))
            if len(last) > 1 and prev["tipTravelErrorPx"] is not None:
                old = last[-2]
                d["tipAccelerationErrorPx"] = float(
                    np.linalg.norm(
                        delta - np.array([prev["tipDx"] - old["tipDx"], prev["tipDy"] - old["tipDy"]])
                    )
                )
        if a is not None and b is not None:
            u, v = x - a, y - b
            na, nb = np.linalg.norm(u), np.linalg.norm(v)
            d["lengthErrorPx"] = float(nb - na)
            if min(na, nb) >= 2:
                d["headingDeg"] = degrees(atan2(u[0] * v[1] - u[1] * v[0], float(u @ v)))
    return d


def draw_links(image, size, rows, roi):
    from PIL import ImageDraw

    w, h = size
    pad = (image.height - h) // 2
    for col, (row, color) in enumerate(zip(rows, ("#28ffed", "#ff9a42"))):
        grip, tip = (vector(row, n, roi) for n in ("grip", "tip"))
        if grip is None or tip is None:
            continue
        for index in (col, 2):
            # Clip a link to its panel, including off-camera endpoints.
            box = (index * w, pad, (index + 1) * w, pad + h)
            pane = image.crop(box)
            pen = ImageDraw.Draw(pane)
            pen.line([tuple(grip), tuple(tip)], fill=color, width=2)
            x, y = grip
            pen.rectangle((x - 4, y - 4, x + 4, y + 4), fill="#0b1123", outline=color, width=2)
            x, y = tip
            pen.ellipse((x - 4, y - 4, x + 4, y + 4), fill=color, outline="#0b1123")
            image.paste(pane, box)
