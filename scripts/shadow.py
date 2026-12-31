"""Compare matched-time silhouettes, without translating, rotating or stretching either subject."""

import argparse
import csv
import itertools
import json
import math
import re
import subprocess
from collections import deque
from contextlib import ExitStack, contextmanager
from pathlib import Path

import numpy as np
from landmarks import directed, draw_links, read
from media import ffmpeg
from PIL import Image, ImageDraw, ImageFont

CYAN = (46, 225, 226)
ORANGE = (255, 151, 64)
WHITE = (242, 248, 255)
INK = (12, 19, 31)
MODES = ("white", "dark", "alpha", "key", "plate")


def fit(im, size):
    im = im.convert("RGBA")
    if im.size == size:
        return im
    w, h = size
    k = min(w / im.width, h / im.height)
    im = im.resize(
        (max(1, round(im.width * k)), max(1, round(im.height * k))),
        Image.Resampling.LANCZOS,
    )
    dest = Image.new("RGBA", size)
    dest.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
    return dest


def numbered(path):
    files = []
    for p in path.glob("*.png"):
        m = re.search(r"(\d+)$", p.stem)
        if not m:
            raise ValueError(f"{p.name} needs a frame number")
        files.append((int(m[1]), p))
    files.sort()
    if not files or any(j != i + 1 for (i, _), (j, _) in itertools.pairwise(files)):
        raise ValueError(f"Use one contiguous numbered PNG sequence in {path}.")
    return [p for _, p in files]


def polygons(path, start, size):
    """Per-frame rotoscoping or interpolated corresponding vertices on a fixed pixel canvas."""
    info = json.loads(path.read_text(encoding="utf-8-sig"))
    if list(size) != info["size"]:
        raise ValueError("Polygon canvas must match --size.")
    keys = info["keys"]
    fs = [k["f"] for k in keys]
    if not fs or fs != sorted(set(fs)):
        raise ValueError("Supply ordered polygon keys.")
    for f in range(start, fs[-1] + 1):
        if f < fs[0]:
            raise ValueError("Polygon keys must cover the start frame")
        idx = max(i for i, v in enumerate(fs) if v <= f)
        a = keys[idx]
        b = keys[min(idx + 1, len(keys) - 1)]
        vertices = a["points"]
        if f != a["f"] and not a.get("hold"):
            if len(vertices) != len(b["points"]):
                raise ValueError("Use corresponding vertices or hold=true before a topology change.")
            u = (f - a["f"]) / (b["f"] - a["f"])
            vertices = (np.asarray(vertices) * (1 - u) + np.asarray(b["points"]) * u).tolist()
        canvas = Image.new("L", size)
        if vertices:
            if len(vertices) < 3:
                raise ValueError("A polygon needs at least three points.")
            ImageDraw.Draw(canvas).polygon([tuple(p) for p in vertices], fill=255)
        yield canvas.convert("RGBA")


@contextmanager
def frames(path, start, size, fps, limit):
    if path.is_dir():
        files = numbered(path)

        def read():
            for p in files[start:]:
                with Image.open(p) as im:
                    yield fit(im, size)

        yield read()
        return
    if path.suffix.lower() == ".json":
        yield polygons(path, start, size)
        return
    w, h = size
    # Map both videos onto the same time grid before selecting frames. Preserve the full field of view.
    filters = (
        f"setpts=PTS-STARTPTS,fps={fps}:round=near,trim=start_frame={start},"
        f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,format=rgba,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black@0,setsar=1"
    )
    cmd = [
        ffmpeg(),
        "-loglevel",
        "error",
        "-nostdin",
        "-i",
        str(path),
        "-an",
        "-vf",
        filters,
    ]
    if limit:
        cmd += ["-frames:v", str(limit)]
    cmd += ["-pix_fmt", "rgba", "-f", "rawvideo", "pipe:1"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)

    def read():
        while True:
            buf = proc.stdout.read(w * h * 4)
            if not buf:
                if proc.wait():
                    raise ValueError(f"Failed to decode {path.name}.")
                return
            if len(buf) != w * h * 4:
                raise ValueError("Incomplete decoded frame")
            yield Image.frombytes("RGBA", size, buf)

    try:
        yield read()
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.terminate()
        proc.wait()


def binary(im, mode, threshold, background):
    a = np.asarray(im)
    valid = a[:, :, 3] >= 128
    if mode == "alpha":
        return a[:, :, 3] >= threshold
    if mode in ("dark", "white"):
        y = np.asarray(im.convert("L"))
        return (y >= threshold if mode == "white" else y < threshold) & valid
    if background is None:
        raise ValueError("A key color or a clean plate is required.")
    distance = np.max(np.abs(a[:, :, :3].astype(np.int16) - background), axis=2)
    return (distance > threshold) & valid


def axis(mask):
    yy, xx = np.nonzero(mask)
    if len(xx) < 8:
        return None
    p = np.stack((xx, yy), axis=1).astype(float)
    center = p.mean(axis=0)
    p -= center
    values, vectors = np.linalg.eigh(p.T @ p)
    if values[-1] < 3 * values[0]:
        return None
    v = vectors[:, -1]
    # Ignore isolated pixels from antialiasing or mask noise at either end.
    ends = np.quantile(p @ v, [0.005, 0.995])
    return v, center + ends[:, None] * v


def contour(mask):
    padded = np.pad(mask, 1)
    return mask & ~(padded[1:-1, :-2] & padded[1:-1, 2:] & padded[:-2, 1:-1] & padded[2:, 1:-1])


def boundary(a, b, radius):
    """Precision and recall of inner contours within a circular pixel tolerance."""
    if not a.any() and not b.any():
        return {"boundaryPrecision": None, "boundaryRecall": None, "boundaryF": None}
    left, right = contour(a), contour(b)

    def fraction(test, goal):
        yy, xx = np.nonzero(test)
        if not len(xx) or not goal.any():
            return 0.0
        pad = np.pad(goal, radius)
        same = np.zeros(len(xx), dtype=bool)
        for dy in range(-radius, radius + 1):
            span = math.isqrt(radius * radius - dy * dy)
            for dx in range(-span, span + 1):
                same |= pad[yy + radius + dy, xx + radius + dx]
        return float(same.mean())

    p, r = fraction(right, left), fraction(left, right)
    return {
        "boundaryPrecision": p,
        "boundaryRecall": r,
        "boundaryF": 2 * p * r / (p + r) if p + r else 0.0,
    }


def measure(a, b, blade=False, tolerance=2):
    common = int(np.count_nonzero(a & b))
    union = int(np.count_nonzero(a | b))
    data = {
        "iou": common / union if union else None,
        "missing": int(a.sum()) - common,
        "extra": int(b.sum()) - common,
        "dx": None,
        "dy": None,
        "angleDeg": None,
        "endErrorPx": None,
    }
    if common == union and union:
        data.update(dx=0.0, dy=0.0)
    if a.any() and b.any():
        y, x = np.array(np.nonzero(b)).mean(axis=1) - np.array(np.nonzero(a)).mean(axis=1)
        data.update(dx=float(x), dy=float(y))
        if blade:
            one, two = axis(a), axis(b)
            if one and two:
                va, pa = one
                vb, pb = two
                data["angleDeg"] = math.degrees(math.acos(min(1.0, abs(float(va @ vb)))))
                data["endErrorPx"] = float(
                    min(np.linalg.norm(pa - p, axis=1).max() for p in (pb, pb[::-1]))
                )
    data.update(boundary(a, b, tolerance))
    return data


class MotionMap:
    """Keep shot-local pixel counts and compare signed silhouette changes."""

    def __init__(self, shape, first):
        self.first = first
        self.last = None
        self.missing, self.extra, self.motion = np.zeros((3, *shape), dtype=np.uint32)
        self.count = 0
        self.agree = self.total = 0
        self.worst = None

    def update(self, a, b, valid):
        self.missing += a & ~b
        self.extra += b & ~a
        ratio = None
        error = 0
        if self.last is not None:
            left, right, visible = self.last
            # An occluder moving out of the way is not subject movement.
            overlap = visible & valid
            da = (a ^ left) & overlap
            db = (b ^ right) & overlap
            shared = da & db & (a == b)
            union = da | db
            diff = union & ~shared
            self.motion += diff
            total = int(union.sum())
            error = int(diff.sum())
            if total:
                self.total += total
                self.agree += total - error
                ratio = (total - error) / total
            if error and (not self.worst or error > self.worst["pixels"]):
                self.worst = {"frame": self.first + self.count, "pixels": error}
        self.last = a, b, valid
        self.count += 1
        return {"motionAgreement": ratio, "motionMismatchPx": error}

    def save(self, out):
        h, w = self.motion.shape
        name = f"motion-{self.first:05d}.png"
        pad = max(32, w // 14)
        page = Image.new("RGB", (3 * w, h + pad), INK)
        pen = ImageDraw.Draw(page)
        font = ImageFont.load_default(size=max(10, round(w * 0.026)))
        peak = max(1, int(max(self.extra.max(), self.missing.max(), self.motion.max())))
        panes = [
            (self.missing, CYAN, "Missing"),
            (self.extra, ORANGE, "Extra"),
            (self.motion, (207, 164, 255), "Motion mismatch"),
        ]
        for i, (data, tint, label) in enumerate(panes):
            # Shared square-root scaling keeps a fast, thin blade visible beside a long hold.
            intensity = np.sqrt(data.astype(float) / peak)[:, :, None]
            pixels = np.array([18, 27, 43]) * (1 - intensity) + np.array(tint) * intensity
            page.paste(Image.fromarray(pixels.astype("uint8")), (i * w, pad))
            pen.text((i * w + 8, pad // 2), label, fill=tint, font=font, anchor="lm")
        page.save(out / name)
        return {
            "start": self.first,
            "end": self.first + self.count - 1,
            "image": name,
            "scalePeak": peak,
            "motionAgreement": self.agree / self.total if self.total else None,
            "worstTransition": self.worst,
            "missingPixelFrames": int(self.missing.sum()),
            "extraPixelFrames": int(self.extra.sum()),
            "mismatchPixelFrames": int(self.motion.sum()),
        }


def panel(a, b, src, dst, i, d, blade):
    w, h = src.size
    pad = max(28, round(w * 0.061))
    image = Image.new("RGB", (w * 3, h + pad * 2), INK)
    fields = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=max(12, round(w * 0.029)))
    small = ImageFont.load_default(size=max(11, round(w * 0.025)))
    for col, (raw, mask, tint, title) in enumerate(
        ((src, a, CYAN, "Source"), (dst, b, ORANGE, "Candidate"))
    ):
        pixels = np.array(raw.convert("RGB")) * 0.58
        pixels[mask] = 0.35 * pixels[mask] + 0.65 * np.asarray(tint)
        image.paste(Image.fromarray(pixels.astype("uint8")), (col * w, pad))
        fields.text((col * w + 10, pad / 2), title, fill=tint, font=font, anchor="lm")
    pixels = np.full((h, w, 3), [22, 32, 49], dtype=np.uint8)
    pixels[a] = CYAN
    pixels[b] = ORANGE
    pixels[a & b] = WHITE
    image.paste(Image.fromarray(pixels), (w * 2, pad))
    score = "No visible mask" if d["iou"] is None else f"Overlap   {d['iou'] * 100:.1f}%"
    if d["boundaryF"] is not None:
        score += f"   /   Edge  {100 * d['boundaryF']:.1f}%"
    fields.text((2 * w + 10, pad / 2), score, fill=WHITE, font=font, anchor="lm")
    y = h + 1.5 * pad
    fields.text(
        (10, y),
        f"Frame  {i:04d}     |     Missing  {d['missing']} px",
        fill=CYAN,
        font=small,
        anchor="lm",
    )
    fields.text((w + 10, y), f"Extra  {d['extra']} px", fill=ORANGE, font=small, anchor="lm")
    label = "White shows shared pixels"
    if blade and d["angleDeg"] is not None:
        label = f"Axis  {d['angleDeg']:.1f} deg    |    Ends  {d['endErrorPx']:.1f} px"
    if d.get("tipPx") is not None:
        label = f"Tip  {d['tipPx']:.1f} px"
        if d.get("headingDeg") is not None:
            label += f"   /   Heading  {d['headingDeg']:+.1f} deg"
    fields.text((w * 2 + 10, y), label, fill=WHITE, font=small, anchor="lm")
    return image


def run(a):
    size = tuple(a.size)
    if (
        not all(n >= 160 and n % 2 == 0 for n in size)
        or a.fps <= 0
        or (a.frames is not None and a.frames < 1)
    ):
        raise ValueError("Supply even dimensions of at least 160, a positive FPS and a positive length.")
    if a.roi:
        x, y, w, h = a.roi
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > size[0] or y + h > size[1]:
            raise ValueError("ROI must be inside the comparison canvas.")
        region = np.zeros(size[::-1], dtype=bool)
        region[y : y + h, x : x + w] = True
    if not 0 <= a.edge_px <= 12:
        raise ValueError("Use a contour tolerance from 0 to 12 pixels.")
    if bool(a.source_points) != bool(a.candidate_points):
        raise ValueError("Supply both landmark tracks.")
    points = [read(p, size, a.fps) if p else {} for p in (a.source_points, a.candidate_points)]
    cuts = set(a.cuts or ())
    if any(f < 0 for f in cuts):
        raise ValueError("Cut indices use the zero-based comparison timeline.")
    a.out.mkdir(parents=True, exist_ok=True)
    if any(a.out.iterdir()):
        raise FileExistsError("Use a new comparison directory")
    radius = a.search_lag
    if radius < 0 or radius > 60 or (a.frames and a.frames <= radius * 2):
        raise ValueError("Lag search must be 0..60 and shorter than half the interval")
    window = deque(maxlen=radius * 2 + 1)
    scores = {lag: [0, 0] for lag in range(-radius, radius + 1)}
    shots = []
    rows = []
    totals = [0, 0]
    video = None
    maps = []
    current = None
    with ExitStack() as stack:
        ignore = (
            stack.enter_context(frames(a.ignore_mask, 0, size, a.fps, a.frames)) if a.ignore_mask else None
        )
        valid = np.ones(size[::-1], dtype=bool)
        sides = []
        for side in ("source", "candidate"):
            options = vars(a)
            start = options[side + "_start"]
            threshold = options[side + "_threshold"]
            if start < 0 or not 1 <= threshold <= 255:
                raise ValueError("Use nonnegative starts and thresholds from 1 to 255")
            raw = stack.enter_context(frames(options[side], start, size, a.fps, a.frames))
            m = options[side + "_mask"]
            masks = stack.enter_context(frames(m, start, size, a.fps, a.frames)) if m else None
            mode = options[side + "_mode"]
            bg = None
            if mode == "key":
                key = options[side + "_key"].lstrip("#")
                if not re.fullmatch("[A-Fa-f0-9]{6}", key):
                    raise ValueError("Use a 6-digit RGB key")
                bg = np.array(list(bytes.fromhex(key)), dtype=np.int16)
            if mode == "plate":
                with Image.open(options[side + "_plate"]) as im:
                    bg = np.array(fit(im, size), dtype=np.int16)[:, :, :3]
            sides.append((raw, masks, mode, threshold, bg))
        try:
            while not a.frames or len(rows) < a.frames:
                pair = []
                for raw, masks, mode, threshold, bg in sides:
                    picture = next(raw, None)
                    mat = next(masks, None) if masks else picture
                    if (mat is None) != (picture is None) and picture is not None:
                        raise ValueError("Mask ends before its corresponding footage.")
                    if picture is None:
                        continue
                    mask = binary(mat, mode, threshold, bg)
                    if a.roi:
                        mask &= region
                    pair.append((picture, mask))
                if not pair and not a.frames:
                    break
                if len(pair) != 2:
                    raise ValueError(
                        f"Source lengths disagree at frame {len(rows)}. Specify a shared range."
                    )
                (src, ref), (dst, actual) = pair
                i = len(rows)
                if ignore:
                    exclusion = next(ignore, None)
                    if exclusion is None:
                        raise ValueError("The local ignore mask ends before the comparison.")
                    valid = ~binary(exclusion, "white", 128, None)
                    ref &= valid
                    actual &= valid
                for side, mask in enumerate((ref, actual)):
                    totals[side] += int(mask.sum())
                markers = [
                    points[0].get(i + a.source_start, {}),
                    points[1].get(i + a.candidate_start, {}),
                ]
                cut = not i or i in cuts or any(v.get("cut") for v in markers)
                if cut:
                    shots.append((i, {lag: [0, 0] for lag in scores}))
                    window.clear()
                    if a.motion_map:
                        if current is not None:
                            maps.append(current.save(a.out))
                        current = MotionMap(ref.shape, i)
                if radius:
                    window.append((np.packbits(ref), np.packbits(actual), np.packbits(valid)))
                    if len(window) == window.maxlen:
                        center = window[radius][0]
                        for lag, score in scores.items():
                            other = window[radius + lag][1]
                            common = int(np.unpackbits(center & other).sum())
                            visible = window[radius][2] & window[radius + lag][2]
                            union = int(np.unpackbits((center | other) & visible).sum())
                            for dest in (score, shots[-1][1][lag]):
                                dest[0] += common
                                dest[1] += union
                data = measure(ref, actual, a.blade, a.edge_px)
                if current is not None:
                    data.update(current.update(ref, actual, valid))
                if ignore:
                    data["excludedPx"] = int((~valid).sum())
                if a.source_points:
                    data.update(directed(*markers, [] if cut else rows, a.roi))
                rows.append(
                    {
                        "frame": i,
                        "sourceFrame": i + a.source_start,
                        "candidateFrame": i + a.candidate_start,
                        **data,
                    }
                )
                frame = panel(ref, actual, src, dst, i + a.source_start, data, a.blade)
                if a.source_points:
                    draw_links(frame, size, markers, a.roi)
                if video is None:
                    video = subprocess.Popen(
                        [
                            ffmpeg(),
                            "-v",
                            "error",
                            "-nostdin",
                            "-f",
                            "rawvideo",
                            "-pix_fmt",
                            "rgb24",
                            "-s",
                            f"{frame.width}x{frame.height}",
                            "-r",
                            str(a.fps),
                            "-i",
                            "pipe:0",
                            "-an",
                            "-c:v",
                            "libx264",
                            "-pix_fmt",
                            "yuv420p",
                            "-crf",
                            "16",
                            "-movflags",
                            "+faststart",
                            str(a.out / "overlay.mp4"),
                        ],
                        stdin=subprocess.PIPE,
                    )
                video.stdin.write(frame.tobytes())
        finally:
            if video:
                video.stdin.close()
                if video.wait():
                    raise RuntimeError("Overlay encoding failed.")
    live = [r for r in rows if r["iou"] is not None]
    if any(v == size[0] * size[1] * len(rows) and v for v in totals):
        raise ValueError("Mask fills every frame. Check alpha, threshold or background key.")
    if not live:
        raise ValueError("Both masks were empty throughout. Check extraction settings.")
    with (a.out / "frames.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = {
        "size": size,
        "fps": a.fps,
        "frames": len(rows),
        "visibleFrames": len(live),
        "meanIoU": sum(r["iou"] for r in live) / len(live),
        "edgeTolerancePx": a.edge_px,
        "meanBoundaryF": sum(r["boundaryF"] for r in live) / len(live),
        "worstContours": sorted(live, key=lambda r: r["boundaryF"])[:8],
        "exactVisibleFrames": sum(r["iou"] == 1 for r in live),
        "bothEmpty": len(rows) - len(live),
        "worst": sorted(live, key=lambda r: r["iou"])[:8],
    }
    if current is not None:
        maps.append(current.save(a.out))
        report["motionMaps"] = maps
    if radius:
        curve = {lag: inter / union for lag, (inter, union) in scores.items() if union}
        if curve:
            best = max(curve, key=lambda lag: (curve[lag], -abs(lag)))
            report["timing"] = {
                "bestCandidateOffsetFrames": best,
                "aggregateIoU": curve,
                "note": "Compare source f against candidate f + offset. The overlay stays unshifted.",
            }
        report["shots"] = []
        for start, counts in shots:
            values = {lag: x / y for lag, (x, y) in counts.items() if y}
            best = max(values, key=lambda k: (values[k], -abs(k))) if values else None
            report["shots"].append(
                {
                    "start": start,
                    "bestCandidateOffsetFrames": best,
                    "aggregateIoU": values,
                }
            )
    if a.source_points:
        report["landmarks"] = {}
        for name in (
            "tipPx",
            "gripPx",
            "headingDeg",
            "lengthErrorPx",
            "tipTravelErrorPx",
            "tipAccelerationErrorPx",
        ):
            valid = [(abs(r[name]), r["frame"]) for r in rows if r[name] is not None]
            item = {"count": len(valid)}
            if valid:
                errors = [v for v, _ in valid]
                item.update(
                    meanAbsolute=float(np.mean(errors)),
                    p95=float(np.percentile(errors, 95)),
                    maximum=max(valid)[0],
                    worstFrame=max(valid)[1],
                )
            report["landmarks"][name] = item
        report["worstTips"] = sorted(
            (r for r in rows if r["tipPx"] is not None), key=lambda r: -r["tipPx"]
        )[:8]
    for k in ("angleDeg", "endErrorPx"):
        values = [r[k] for r in live if r[k] is not None]
        if values:
            report["max" + k[0].upper() + k[1:]] = max(values)
    (a.out / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(f"{len(live)} visible frames, mean IoU {report['meanIoU']:.4f}. Saved {a.out}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("source", "candidate", "out"):
        p.add_argument(field, type=Path)
    for side in ("source", "candidate"):
        p.add_argument(
            f"--{side}-points",
            type=Path,
            help="Frame-indexed grip and tip observations",
        )
        p.add_argument(f"--{side}-mode", choices=MODES, default="white")
        p.add_argument(
            f"--{side}-mask",
            type=Path,
            help="Matching video, PNG folder or keyed polygon JSON",
        )
        p.add_argument(
            f"--{side}-start",
            type=int,
            default=0,
            help="Zero-based frame on the comparison time grid",
        )
        p.add_argument(f"--{side}-threshold", type=int, default=128)
        p.add_argument(f"--{side}-plate", type=Path)
        p.add_argument(f"--{side}-key", default="00FF00")
    p.add_argument("--fps", type=float, required=True)
    p.add_argument("--size", type=int, nargs=2, default=[640, 360])
    p.add_argument("--frames", type=int)
    p.add_argument(
        "--motion-map",
        action="store_true",
        help="Write per-shot missing, extra and direction-of-change heat maps",
    )
    p.add_argument(
        "--ignore-mask",
        type=Path,
        help="White excludes foreground clutter from both masks, starting at comparison frame zero",
    )
    p.add_argument("--roi", nargs=4, type=int, metavar=("X", "Y", "W", "H"))
    p.add_argument(
        "--search-lag",
        type=int,
        default=0,
        help="Compare nearby frames and estimate timing error",
    )
    p.add_argument(
        "--blade",
        action="store_true",
        help="Measure the projected long axis and both ends",
    )
    p.add_argument(
        "--edge-px",
        type=int,
        default=2,
        help="Circular tolerance for boundary F-score, 0..12",
    )
    p.add_argument(
        "--cuts",
        type=int,
        nargs="+",
        help="Local shot starts. Reset motion and timing searches.",
    )
    run(p.parse_args())


if __name__ == "__main__":
    main()
