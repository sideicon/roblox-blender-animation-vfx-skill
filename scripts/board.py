"""Plan proof frames and make review sheets from the rendered cut or its exchanges."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def select(data, direction=None, exchanges=False, impacts=False):
    cuts = sorted(set([0, *data["cuts"]]))
    total = len(data["pos"])
    spans = [(a, b - 1) for a, b in zip(cuts, cuts[1:] + [total])]
    events = (direction or {}).get("events", [])
    if impacts and not data.get("sightlines"):
        raise ValueError("Build a take with spatial effects or contacts for the impacts board.")
    if exchanges and not events:
        raise ValueError("Build with exchanges to make an exchange board.")
    rows = []
    for index, (start, end) in enumerate(spans, 1):
        checks = [r for r in data.get("sightlines", []) if start <= r["f"] <= end]
        if impacts:
            for r in checks:
                rows.append(
                    dict(
                        shot=index,
                        first=start,
                        last=end,
                        f=r["f"],
                        chapter="",
                        events=[r["name"]],
                        review=[[r["name"], r["f"], reason] for reason in r["review"]],
                    )
                )
            continue
        active = [e for e in events if e["f"] <= end and e["end"] >= start]
        # A hold across a camera cut gets a separate proof angle for each setup.
        for group in [[e] for e in active] if exchanges else [active]:
            lo, hi = start, end
            if group:
                lo = max(start, group[0]["f"])
                hi = min(end, group[0]["end"])
            pick = (lo + hi) // 2
            if not group:
                cues = [i for i in range(start, end + 1) if data["events"][i][0]]
                if cues:
                    pick = min(cues, key=lambda i: abs(i - pick))
            chapter = next((b[1] for b in reversed(data["chapters"]) if b[0] <= pick), "")
            warnings = [
                [r["name"], r["f"], reason] for r in checks if lo <= r["f"] <= hi for reason in r["review"]
            ]
            for e in group:
                for f in range(max(start, e["f"]), min(end, e["end"]) + 1):
                    u, v = e["screen"][f - e["f"]]
                    if f not in e["onScreen"]:
                        warnings.append([e["id"], f, "off screen"])
                    elif min(u, v, 1 - u, 1 - v) < 0.06:
                        warnings.append([e["id"], f, "edge"])
            rows.append(
                dict(
                    shot=index,
                    first=start,
                    last=end,
                    f=pick,
                    chapter=chapter,
                    events=[e["id"] for e in group],
                    review=warnings,
                )
            )
    return rows


@lru_cache
def face(size, bold=False):
    for name in (
        ["segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"]
        if bold
        else ["segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf"]
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def export(rows, data, folder, out, mode):
    def file(f):
        return folder / f"{f + 1:05d}.png"

    missing = [r["f"] for r in rows if not file(r["f"]).is_file()]
    if missing:
        raise ValueError("Render the missing take indices with --frames " + " ".join(map(str, missing)))
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise FileExistsError("Choose a new review directory.")
    w, h = data["size"]
    cols = min(len(rows), 3 if w >= h else 4)
    width = max(1080 // cols, 562 if w >= h else 398)
    height = round(width * h / w)
    nrows = 4 if w >= h else 2
    batch = nrows * cols
    color = "#6CE5E2"
    text = "#FAF7EE"
    sub = "#ABBCD3"
    gold = "#FFB975"
    bg = "#09101B"

    def fit(draw, s, f, space):
        if draw.textlength(s, font=f) <= space:
            return s
        while s and draw.textlength(s + "…", font=f) > space:
            s = s[:-1]
        return s + "…"

    for offset in range(0, len(rows), batch):
        group = rows[offset : offset + batch]
        n = (len(group) + cols - 1) // cols
        page = Image.new("RGB", (cols * (width + 20) + 44, 149 + (height + 100) * n), bg)
        d = ImageDraw.Draw(page)
        d.text(
            (32, 24),
            fit(d, str(data["title"]), face(39, True), page.width - 540),
            font=face(39, True),
            fill=text,
        )
        d.text(
            (page.width - 32, 52),
            f"{mode.upper()}    /    {offset // batch + 1:02d}    ·    {data['fps']} FPS",
            font=face(23, True),
            fill=color,
            anchor="rm",
        )
        d.text(
            (34, 83),
            "Frames match Blender. Amber marks flag exchanges near or outside the image edge.",
            font=face(21),
            fill=sub,
        )
        for j, r in enumerate(group):
            x = 32 + (j % cols) * (width + 20)
            y = 135 + (j // cols) * (height + 100)
            with Image.open(file(r["f"])) as plate:
                page.paste(ImageOps.pad(plate.convert("RGB"), (width, height), color=bg), (x, y))
            y += height
            tint = gold if r["review"] else color
            d.rectangle((x, y, x + width - 1, y + 2), tint)
            caption = ", ".join(r["events"]) or r["chapter"]
            label = f"{r['shot']:02d}     {caption}"
            d.text((x, y + 12), fit(d, label, face(23, True), width - 114), font=face(23, True), fill=text)
            d.text((x + width, y + 28), f"F{r['f'] + 1:03d}", font=face(22, True), fill=tint, anchor="rm")
            line = f"{r['first'] + 1:03d} – {r['last'] + 1:03d}    /    {(r['last'] + 1 - r['first']) / data['fps']:.2f} s"
            if r["review"]:
                line += "    /    Check framing"
            d.text((x, y + 45), line, font=face(20), fill=gold if r["review"] else sub)
        page.save(out / f"{mode}-{offset // batch + 1:02d}.jpg", quality=95, subsampling=0)
    (out / "index.json").write_text(json.dumps(rows, indent=2), encoding="utf8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project", type=Path)
    ap.add_argument("out", type=Path, nargs="?")
    ap.add_argument("--frames", type=Path)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--impacts", action="store_true", help="Check each spatial cue against the stage")
    mode.add_argument(
        "--exchanges", action="store_true", help="Review every exchange in each angle it crosses"
    )
    ap.add_argument("--plan", action="store_true", help="Print zero-based indices for render.py --frames")
    args = ap.parse_args()
    data = json.loads((args.project / "replay.json").read_text(encoding="utf8"))
    path = args.project / "direction.json"
    direction = json.loads(path.read_text(encoding="utf8")) if path.exists() else None
    rows = select(data, direction, args.exchanges, args.impacts)
    if args.plan:
        print(*sorted({r["f"] for r in rows}))
        return
    if not args.out:
        ap.error("Choose an output directory or use --plan.")
    export(
        rows,
        data,
        args.frames or args.project / "frames",
        args.out,
        "impacts" if args.impacts else "exchanges" if args.exchanges else "shots",
    )
    print(f"{len(rows)} views. Check framing in {sum(bool(r['review']) for r in rows)} views.")


if __name__ == "__main__":
    main()
