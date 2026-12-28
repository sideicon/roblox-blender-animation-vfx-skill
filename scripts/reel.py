"""Show four renders in sequence with their own mixes, then replay them in sync."""

import argparse
import json
import subprocess
import tempfile
import wave
from pathlib import Path

from detail import TIERS
from media import ffmpeg
from PIL import Image, ImageDraw, ImageFont

COLORS = ("#6BD8BC", "#6CCBFF", "#B1A1FF", "#FFAB64")


def font(size, bold=False):
    for name in (
        ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf")
        if bold
        else ("segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf")
    ):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("projects", type=Path, nargs=4, metavar="PROJECT")
    p.add_argument("out", type=Path)
    args = p.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    takes = [json.loads((folder / "take.json").read_text(encoding="utf-8")) for folder in args.projects]
    stats = [json.loads((folder / "budget.json").read_text(encoding="utf-8")) for folder in args.projects]
    t = takes[0]
    fps, n = t["fps"], t["frames"]
    for i, d in enumerate(takes, 1):
        if any(d[k] != t[k] for k in ("fps", "frames", "rig", "size", "camera", "name")):
            raise ValueError("Compare four builds of the same take.")
        if set(d["detail"].values()) != {i} or len(d["detail"]) != 3:
            raise ValueError("Supply four unmixed tiers in order from 1 to 4.")
    w = 1152
    h = 4 * round(w * t["size"][1] / t["size"][0] / 4)
    W, H = w, h + 112
    bg = "#0B1423"
    white = "#F3F8FF"
    body = font(21)
    label = font(18, True)
    title = font(32, True)

    def picture(index, i, size):
        with Image.open(args.projects[index] / "frames" / f"{i + 1:05d}.png") as im:
            if abs(im.width / im.height - size[0] / size[1]) > 0.02:
                raise ValueError("Rendered aspect ratio differs from the take")
            return im.convert("RGB").resize(size, Image.Resampling.LANCZOS)

    def frame(k, i):
        screen = Image.new("RGB", (W, H), bg)
        pen = ImageDraw.Draw(screen)
        if k < 4:
            accent = COLORS[k]
            pen.text(
                (25, 33),
                f"0{k + 1}    {TIERS[k]}",
                font=title,
                fill=accent,
                anchor="lm",
            )
            pen.text(
                (W - 25, 33),
                t["name"] + "    /    " + t["rig"],
                font=body,
                fill=white,
                anchor="rm",
            )
            screen.paste(picture(k, i, (w, h)), (0, 65))
            d = stats[k]
            text = f"{d['sharedTracks']} FX tracks      /      {d['meshLayers']} mesh layers      /      {d['sounds']} sound cues"
            pen.text((25, H - 24), text, font=body, fill=white, anchor="lm")
            for j, c in enumerate(COLORS):
                pos = W - 205 + j * 46
                pen.rounded_rectangle((pos, H - 27, pos + 37, H - 21), 3, c if j <= k else "#374357")
        else:
            for j, name in enumerate(TIERS):
                x, y = j % 2 * w // 2, j // 2 * H // 2
                pen.text(
                    (x + 18, y + 26),
                    f"0{j + 1}    {name}",
                    font=label,
                    fill=COLORS[j],
                    anchor="lm",
                )
                screen.paste(picture(j, i, (w // 2, h // 2)), (x, y + 53))
            pen.line((W // 2, 0, W // 2, H), fill=bg, width=3)
        return screen.tobytes()

    with tempfile.TemporaryDirectory() as temp:
        mix = Path(temp) / "compare.wav"
        with wave.open(str(mix), "wb") as master:
            master.setparams((2, 2, 48000, 0, "NONE", ""))
            count = round(n * 48000 / fps)
            for k in (0, 1, 2, 3, 3):
                path = args.projects[k] / "audio" / "mix.wav"
                if path.exists():
                    with wave.open(str(path), "rb") as track:
                        if track.getparams()[:4] != (2, 2, 48000, count):
                            raise ValueError("Expected the original project mix")
                        master.writeframes(track.readframes(count))
                else:
                    master.writeframes(bytes(count * 4))
        cmd = [
            ffmpeg(),
            "-v",
            "error",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W}x{H}",
            "-r",
            str(fps),
            "-i",
            "pipe:0",
            "-i",
            str(mix),
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(args.out),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
            for k in range(5):
                for i in range(n):
                    encoder.stdin.write(frame(k, i))
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("FFmpeg failed to encode the tier comparison.")


if __name__ == "__main__":
    main()
