"""Inspect timestamps, encode rendered frames or compare two takes in sync."""

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path


def ffmpeg():
    exe = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise SystemExit("Set FFMPEG to an executable or install imageio-ffmpeg.")


def inspect(a):
    from PIL import Image, ImageChops, ImageDraw, ImageStat

    if a.step < 1 or a.width < 32 or a.start < 0 or (a.end is not None and a.end <= a.start):
        raise SystemExit("Use a positive stride, width >=32 and a nonempty time range.")
    dst = a.out
    dst.mkdir(parents=True, exist_ok=True)
    if any(dst.iterdir()):
        raise SystemExit("Choose a new or empty analysis directory.")
    trim = f"trim=start={a.start}" + (f":end={a.end}" if a.end is not None else "")
    vf = (
        f"setpts=PTS-STARTPTS,{trim},showinfo=checksum=0,"
        f"select=not(mod(n\\,{a.step})),scale={a.width}:-2:flags=lanczos"
    )
    result = subprocess.run(
        [
            ffmpeg(),
            "-hide_banner",
            "-nostdin",
            "-nostats",
            "-i",
            str(a.source),
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            vf,
            "-fps_mode",
            "passthrough",
            "-start_number",
            "0",
            "-q:v",
            "2",
            str(dst / "src_%06d.jpg"),
        ],
        capture_output=True,
        check=False,
        text=True,
        errors="replace",
    )
    if result.returncode:
        raise SystemExit(result.stderr[-2000:])
    rows = re.findall(
        r"showinfo[^\n]*?\bn:\s*(\d+)\s+pts:\s*\S+\s+pts_time:\s*([0-9eE+.-]+)",
        result.stderr,
    )
    files = sorted(dst.glob("src_*.jpg"))
    if not rows or len(files) != len(rows[:: a.step]):
        raise SystemExit(
            "Frame count and timestamps disagree. Check the selected interval and FFmpeg showinfo."
        )
    info = re.search(r"config in time_base:.*?frame_rate:\s*(\d+/\d+)", result.stderr)
    dims = re.search(r"showinfo.*?\bs:(\d+)x(\d+)", result.stderr)
    data = {
        "source": a.source.name,
        "fps_hint": info[1] if info else None,
        "source_size": [int(x) for x in dims.groups()] if dims else None,
        "step": a.step,
        "pts_seconds": [float(row[1]) for row in rows],
        "samples": [],
    }
    prev = None
    for i, ((n, pts), file) in enumerate(zip(rows[:: a.step], files)):
        with Image.open(file) as img:
            img = img.convert("RGB")
        small = img.resize((32, 24))
        delta = (
            None
            if prev is None
            else round(sum(ImageStat.Stat(ImageChops.difference(small, prev)).mean) / 765, 4)
        )
        prev = small
        data["samples"].append(
            {
                "frame": int(n),
                "seconds": float(pts),
                "image": file.name,
                "change": delta,
            }
        )
        img.thumbnail((300, 220))
        if i % 16 == 0:
            cw, ch = img.width + 8, img.height + 26
            cols = min(4, len(files) - i)
            sheet = Image.new(
                "RGB",
                (cols * cw, ((min(16, len(files) - i) + cols - 1) // cols) * ch),
                "#11141a",
            )
            draw = ImageDraw.Draw(sheet)
        x, y = (i % 16 % cols) * cw + 4, ((i % 16) // cols) * ch + 3
        sheet.paste(img, (x, y))
        draw.text(
            (x + 3, y + img.height + 3),
            f"{int(n):04d}    {float(pts):.4f}s",
            fill="#e9f5ff",
        )
        if i % 16 == 15 or i == len(files) - 1:
            sheet.save(dst / f"sheet_{i // 16:03d}.jpg", quality=94)
    (dst / "timing.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"{len(rows)} decoded, {len(files)} sampled. Review {dst}/sheet_*.jpg and timing.json")


def encode(a):
    data = json.loads((a.project / "take.json").read_text(encoding="utf-8"))
    folder = a.frames or a.project / "frames"
    count = data["frames"]
    missing = [i for i in range(1, count + 1) if not (folder / f"{i:05}.png").is_file()]
    if missing:
        raise SystemExit(f"Missing {len(missing)} frames, starting at {missing[0]}")
    out = a.out or a.project / ("blocking.mp4" if data.get("blocking") else "film.mp4")
    if a.before_video:
        if a.no_replay or not (a.project / "replay.json").is_file():
            raise SystemExit("--before-video needs a project with replay data and replay enabled.")
        if (
            not a.before_video.is_file()
            or a.before_video.suffix.lower() != ".mp4"
            or a.before_video.resolve() == out.resolve()
        ):
            raise SystemExit("Choose a separate existing MP4 for --before-video.")
    if not a.no_replay and (a.project / "replay.json").is_file() and out.with_suffix(".html").exists():
        raise SystemExit("A replay with that name already exists. Use a new --out or --no-replay.")
    cmd = [
        ffmpeg(),
        "-hide_banner",
        "-nostdin",
        "-loglevel",
        "error",
        "-n",
        "-framerate",
        str(data["fps"]),
        "-start_number",
        "1",
        "-i",
        str(folder / "%05d.png"),
    ]
    if data.get("sfx") and not data.get("blocking"):
        cmd += [
            "-i",
            str(a.project / "audio" / "mix.wav"),
            "-c:a",
            "aac",
            "-b:a",
            "256k",
        ]
    cmd += [
        "-t",
        f"{count / data['fps']:.9f}",
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out),
    ]
    subprocess.run(cmd, check=True)
    print(out)
    if not a.no_replay and (a.project / "replay.json").is_file():
        from replay import write

        write(a.project, video=out, embed=a.embed_replay, before=a.before_video, orbit=not a.no_orbit)


def preview(a):
    """Share a loop and a full-resolution still from a reviewed range of rendered frames."""
    data = json.loads((a.project / "take.json").read_text(encoding="utf-8"))
    folder = a.frames or a.project / "frames"
    if a.out.suffix.lower() != ".gif" or not 0 <= a.start < a.end < data["frames"]:
        raise SystemExit("Choose a .gif file and an inclusive zero-based range in this take.")
    if not (1 <= a.step <= data["fps"] and 128 <= a.width <= 1920):
        raise SystemExit("Check the sampling step and GIF width (128 to 1920).")
    if not 0 <= a.poster < data["frames"]:
        raise SystemExit("Choose a poster frame within the take.")
    still = a.out.with_suffix(".jpg")
    if a.out.exists() or still.exists():
        raise SystemExit("Choose a new name for the GIF and JPG.")
    # Avoid repeating the authored one-frame flash on every loop.
    muted = set(data.get("accents", []))
    clean = [f for f in range(a.start, a.end + 1) if f not in muted]
    if len(clean) < 2 or a.poster in muted:
        raise SystemExit("Choose a range and still away from the impact grades.")

    def frame(f):
        return folder / f"{f + 1:05d}.png"

    sequence = [
        frame(f if f not in muted else min(clean, key=lambda v: abs(f - v)))
        for f in range(a.start, a.end + 1, a.step)
    ]
    if len(sequence) < 2 or not all(file.is_file() for file in [*sequence, frame(a.poster)]):
        raise SystemExit("Render the requested range and poster before exporting.")
    a.out.parent.mkdir(exist_ok=True, parents=True)
    base = [ffmpeg(), "-nostdin", "-loglevel", "error", "-n"]
    filt = (
        f"scale={a.width}:-2:flags=lanczos,split[a][b];"
        "[a]palettegen=stats_mode=diff:max_colors=224[p];"
        "[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle"
    )
    cmd = base + [
        "-f",
        "image2pipe",
        "-framerate",
        str(data["fps"] / a.step),
        "-vcodec",
        "png",
        "-i",
        "pipe:0",
        "-filter_complex",
        filt,
        "-loop",
        "0",
        str(a.out),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        for file in sequence:
            encoder.stdin.write(file.read_bytes())
        encoder.stdin.close()
        if encoder.wait():
            raise SystemExit("FFmpeg failed to write the loop.")
    subprocess.run(
        base
        + [
            "-i",
            str(frame(a.poster)),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            "-pix_fmt",
            "yuvj444p",
            str(still),
        ],
        check=True,
    )
    print(f"{a.out} ({a.out.stat().st_size / 1e6:.2f} MB), {still}")


def compare(a):
    """Stack source and render on the take clock. Only the second input can supply audio."""
    take = json.loads((a.project / "take.json").read_text(encoding="utf-8"))
    render = a.video or a.project / ("blocking.mp4" if take.get("blocking") else "film.mp4")
    fps, count = take["fps"], take["frames"]
    w, h = take["size"]
    if a.start < 0 or a.width < 240 or a.width % 2:
        raise SystemExit("Use a nonnegative start and even panel width of at least 240 px.")
    h = max(2, 2 * round(a.width * h / w / 2))
    w = a.width
    font = next(
        (
            p
            for p in (
                Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeuib.ttf",
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
                Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            )
            if p.is_file()
        ),
        None,
    )
    typeface = "fontfile='" + font.as_posix().replace(":", r"\:") + "':" if font else ""
    names = ("BEFORE", "AFTER") if a.before else ("REFERENCE", "BLENDER")
    height = max(32, 2 * round(w * 0.022))
    pad = height // 2
    commands = []
    for i, (name, color) in enumerate(zip(names, ("B7C7DB", "4FF4EC"))):
        # Trim after resetting the first PTS. Letterbox instead of stretching unlike aspect ratios.
        panel = (
            f"[{i}:v:0]setpts=PTS-STARTPTS,trim=start={a.start if i == 0 else 0},"
            f"setpts=PTS-STARTPTS,fps={fps},trim=end_frame={count},"
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,"
            f"setsar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"
        )
        if not a.plain:
            counter = r"%{eif\:n+1\:d\:3}" + f"  /  {count}"
            panel += (
                f",pad={w}:{h + height}:0:{height}:color=0x0B1120,"
                f"drawbox=x=0:y=0:w={max(4, w // 196)}:h={height}:color=0x{color}:t=fill,"
                f"drawtext={typeface}text='{name}':x={pad}:y=({height}-text_h)/2:"
                f"fontsize={int(height * 0.43)}:fontcolor=0x{color},"
                f"drawtext={typeface}text='{counter}':x=w-text_w-{pad}:y=({height}-text_h)/2:"
                f"fontsize={int(height * 0.39)}:fontcolor=0xECF1F8"
            )
        commands.append(panel + f"[p{i}]")
    commands.append("[p0][p1]" + ("vstack" if w > h else "hstack") + "=shortest=1[out]")
    cmd = [
        ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-n",
        "-i",
        str(a.source),
        "-i",
        str(render),
        "-filter_complex",
        ";".join(commands),
        "-map",
        "[out]",
    ]
    if not a.silent:
        cmd += ["-map", "1:a:0?", "-c:a", "aac", "-b:a", "224k"]
    cmd += [
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-shortest",
        "-movflags",
        "+faststart",
        str(a.out),
    ]
    subprocess.run(cmd, check=True)
    print(a.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(required=True)
    see = subs.add_parser("inspect")
    see.add_argument("source", type=Path)
    see.add_argument("out", type=Path)
    see.add_argument("--start", type=float, default=0)
    see.add_argument("--end", type=float)
    see.add_argument("--step", type=int, default=1)
    see.add_argument("--width", type=int, default=640)
    see.set_defaults(run=inspect)
    mux = subs.add_parser("encode")
    mux.add_argument("project", type=Path)
    mux.add_argument("--frames", type=Path)
    mux.add_argument("--out", type=Path)
    mux.add_argument("--no-orbit", action="store_true", help="Leave 3D data out of the replay page")
    mux.add_argument("--before-video", type=Path, help="Original MP4 on the same clock for A/B replay")
    mode = mux.add_mutually_exclusive_group()
    mode.add_argument("--no-replay", action="store_true", help="Skip the offline replay page")
    mode.add_argument(
        "--embed-replay",
        action="store_true",
        help="Embed the MP4 in a portable replay page",
    )
    mux.set_defaults(run=encode)
    poster = subs.add_parser("preview", help="Export a silent GIF and full-size JPEG from rendered PNGs")
    poster.add_argument("project", type=Path)
    poster.add_argument("out", type=Path)
    poster.add_argument("--start", type=int, required=True)
    poster.add_argument("--end", type=int, required=True)
    poster.add_argument("--poster", type=int, required=True)
    poster.add_argument("--frames", type=Path)
    poster.add_argument("--step", type=int, default=2)
    poster.add_argument("--width", type=int, default=640)
    poster.set_defaults(run=preview)
    review = subs.add_parser("compare", help="Stack a local source above or beside the rendered project")
    review.add_argument("source", type=Path)
    review.add_argument("project", type=Path)
    review.add_argument("out", type=Path)
    review.add_argument("--video", type=Path, help="Use a custom encoded movie for the second panel")
    review.add_argument("--width", type=int, default=1024, help="Width of each panel in pixels")
    review.add_argument("--start", type=float, default=0, help="First input offset in seconds")
    review.add_argument("--before", action="store_true", help="Label panels Before and After")
    review.add_argument(
        "--plain",
        action="store_true",
        help="Omit labels if drawtext or fonts are unavailable",
    )
    review.add_argument("--silent", action="store_true", help="Omit audio from both panels")
    review.set_defaults(run=compare)
    args = parser.parse_args()
    args.run(args)
