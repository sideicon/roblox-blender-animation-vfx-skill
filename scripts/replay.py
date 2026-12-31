"""Build an offline replay with camera-correct motion paths, contact windows and chapters."""

import argparse
import base64
import html
import itertools
import json
import math
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote


def chapters(t, cuts):
    custom = t.get("replay", {}).get("chapters")
    if custom is not None:
        if (
            not custom
            or not isinstance(custom, list)
            or any(
                not isinstance(row, list)
                or len(row) != 3
                or type(row[0]) != int
                or not 0 <= row[0] < t["frames"]
                or not all(isinstance(c, str) for c in row[1:])
                for row in custom
            )
            or custom[0][0] != 0
            or any(b[0] <= a[0] for a, b in itertools.pairwise(custom))
        ):
            raise ValueError(
                "Replay chapters must begin at 0 and use increasing [frame, title, note] rows."
            )
        return custom
    if t.get("beats") and t["beats"][0]["start"] == 0:
        return [
            [
                b["start"],
                b["action"].title(),
                f"Load at frame {b['load'] + 1}, peak at {b['contact'] + 1}, recover by {b['ready'] + 1}.",
            ]
            for b in t["beats"]
        ]
    marks = {m["f"]: str(m["name"]) for m in t.get("marks", [])}
    starts = cuts if len(cuts) > 1 else sorted({0, *marks})
    return [
        [
            f,
            marks.get(f, "Shot " + str(i + 1)),
            " · ".join(
                name
                for k, name in sorted(marks.items())
                if f <= k < (starts[i + 1] if i + 1 < len(starts) else t["frames"])
            ),
        ]
        for i, f in enumerate(starts)
    ]


def sightlines(t, samples, events, timing):
    """Check camera-to-contact segments against oriented solid stage boxes."""
    from framing import intersects
    from mathutils import Vector
    from motion import tr, rot

    obstacles = [
        (a["name"], (tr(a["p"]) @ rot(a.get("r", [0, 0, 0]))).inverted(), Vector(a["size"]) * 0.5)
        for a in t.get("stage", [])
        if a.get("shape", "box") == "box"
    ]
    w, h = t["size"]
    marks = {m["f"]: m["name"] for m in t.get("marks", [])}
    out = []
    for f, (kind, p) in enumerate(events):
        if p is None or kind not in (1, 2, 3, 4, 5, 6, 7):
            continue
        eye = samples[f]["cam"].translation
        xy = timing[f][1]
        notes = []
        if xy is None or not (0 <= xy[0] <= w and 0 <= xy[1] <= h):
            notes.append("off screen")
        else:
            if min(xy[0] / w, 1 - xy[0] / w, xy[1] / h, 1 - xy[1] / h) < 0.06:
                notes.append("near edge")
            for label, inv, r in obstacles:
                end = inv @ p
                # A target embedded in a wall should not flag the wall itself.
                if all(abs(v) <= radius + 0.005 for v, radius in zip(end, r)):
                    continue
                if intersects(inv @ eye, end, r):
                    notes.append("behind " + label)
                    break
        out.append(dict(f=f, name=marks.get(f, "Cue"), review=notes))
    return out


def collect(t, parts, samples, tracks, checks):
    from mathutils import Vector
    from motion import matrix, r6name, reference

    width, height = t["size"]
    n = t["frames"]
    rig = t["rig"]
    cuts = [i for i, row in enumerate(samples) if not i or row["cut"]]
    trails = []
    legend = []
    swatch = ["#61ecff", "#ff804b", "#b4ff76", "#eb91ff", "#ffee75", "#8b9aff"]
    events = [(0, None) for _ in range(n)]
    bank = {d["name"]: d for d in tracks}

    def add(label, points):
        trails.append(points)
        legend.append([label, swatch[len(legend) % len(swatch)]])

    def at(actor, f, p):
        body = samples[f]["actors"][actor]["body"]
        part = r6name(p["part"]) if rig == "R6" else p["part"]
        off = p.get("offset", [0, 0, 0])
        return body[part] @ Vector(p.get("r6offset", off) if rig == "R6" else off)

    for e in t.get("strikes", []):
        front = bank.get("RX." + e["id"] + ".Front")
        if front:
            points = [[None, None] for _ in range(n)]
            for f, (pose, _) in enumerate(front["keys"], front["start"]):
                points[f] = [None, matrix(pose).translation]
            add(e["id"] + " front", points)
            events[e["hit"]] = (5, points[e["hit"]][1])
    for a in t["actors"]:
        who = a["id"]
        probes = a.get("probes", {})
        if "tip" in probes and "grip" in probes:
            add(
                who,
                [[at(who, f, probes["grip"]), at(who, f, probes["tip"])] for f in range(n)],
            )
        else:
            left, right = [
                {"part": part, "offset": off}
                for part, off in (reference(rig)["sockets"][side + "Grip"] for side in ("Left", "Right"))
            ]
            for name, p in (("L", left), ("R", right)):
                add(who + " " + name, [[None, at(who, f, p)] for f in range(n)])
        if "shield" in probes:
            add(
                who + " shield",
                [
                    [
                        at(who, f, probes["rim"]) if "rim" in probes else None,
                        at(who, f, probes["shield"]),
                    ]
                    for f in range(n)
                ],
            )
    for b in t.get("beats", []):
        if b["action"] not in ("duck", "backstep", "left", "right", "heave"):
            for f in range(b["contact"], b["holdEnd"] + 1):
                events[f] = (4, None)
    for j, e in enumerate(t.get("fx", []), 1):
        if e["kind"] == "beam":
            pts = [[None, None] for _ in range(n)]
            for key in ("heart", "core"):
                track = bank.get(f"{j:02d}.beam.{key}")
                if track:
                    for f, (mat, size) in enumerate(track["keys"], track["start"]):
                        m = matrix(mat)
                        p = m.translation.copy()
                        if key == "core":
                            v = m.to_3x3() @ Vector((0, 0, size[2] * 0.5))
                            pts[f] = [p + v, p - v]
                        else:
                            pts[f] = [None, p]
            if any(p[1] is not None for p in pts):
                add(e.get("actor", t["actors"][0]["id"]) + " energy", pts)
                for key, k in (("fire", 5), ("hit", 4), ("boost", 6)):
                    events[e[key]] = (k, pts[e[key]][1])
        if e["kind"] == "quake":
            events[e["f"]] = (7, Vector(e["point"]) if "point" in e else None)
        if e["kind"] == "burst" and events[e["f"]][0] == 0:
            events[e["f"]] = (4, Vector(e["point"]) if "point" in e else None)
    for h in checks["hits"]:
        events[h["f"]] = (
            {"blade": 1, "body": 2, "shield": 3}[h["kind"]],
            Vector(h["point"]),
        )
    for e in t.get("fx", []):
        if e["kind"] == "bind":
            for f, p in enumerate(e["path"], e["f"]):
                if events[f][0] == 1:
                    events[f] = (1, Vector(p))
    if t.get("volleys") and not t.get("blocking"):
        from volley import anchor, tip

        for e in t["volleys"]:
            for i in range(e["count"]):
                trk = bank[f"RX.{e['id']}.Tip{i}"]
                points = [[None, None] for _ in range(n)]
                for f, (cf, size) in enumerate(trk["keys"], trk["start"]):
                    points[f] = [matrix(cf) @ Vector((0, 0, size[2] * 0.5)), tip(trk, f)]
                add(f"{e['id']} {i + 1}", points)
                legend[-1][1] = "#" + e["colors"][i % 2]
                hit = e["hit"] + i * e["interval"]
                if events[hit][0] in (0, 4):
                    events[hit] = (4, points[hit][1])
            if "finish" in e and events[e["finish"]][0] == 0:
                events[e["finish"]] = (6, anchor(e, rig, samples, e["finish"], True))
    pos = []
    timing = []
    for f, row in enumerate(samples):
        if f in cuts:
            reset = f
        view = row["cam"].inverted()
        lens = height * 0.5 / math.tan(math.radians(row["fov"]) * 0.5)

        def screen(p, view=view, lens=lens):
            if p is None:
                return None
            x, y, z = view @ p
            if z >= -0.03:
                return None
            return [
                round(width * 0.5 - lens * x / z, 2),
                round(height * 0.5 + lens * y / z, 2),
            ]

        pos.append(
            [
                [screen(track[f][0])] + [screen(track[i][1]) for i in range(f, max(reset, f - 5) - 1, -1)]
                for track in trails
            ]
        )
        k, p = events[f]
        timing.append([k, screen(p)])
    return {
        "sightlines": sightlines(t, samples, events, timing),
        "title": str(t.get("replay", {}).get("title", t["name"])),
        "size": t["size"],
        "fps": t["fps"],
        "rig": rig,
        "cuts": cuts,
        "pos": pos,
        "legend": legend,
        "events": timing,
        "chapters": chapters(t, cuts),
        "flashes": bool(t.get("accents")),
        **(
            {
                "exchanges": [
                    {
                        k: r[k]
                        for k in (
                            "id",
                            "f",
                            "end",
                            "kind",
                            "actor",
                            "target",
                            "material",
                            "speed",
                            "reaction",
                            "responseScale",
                        )
                    }
                    for r in samples[0]["direction"]["events"]
                ]
            }
            if "direction" in samples[0]
            else {}
        ),
    }


def analyze(project, t, parts, samples, tracks):
    from contact import report

    checks = report(t, parts, samples)
    (project / "contacts.json").write_text(json.dumps(checks, indent=2), encoding="utf8")
    if checks.get("missing") or checks.get("unexpected"):
        raise ValueError("Contact windows disagree with geometry. Inspect contacts.json.")
    if checks["nearCamera"]:
        print(
            "Review props near the lens in contacts.json at indices", [q["f"] for q in checks["nearCamera"]]
        )
    data = collect(t, parts, samples, tracks, checks)
    flagged = [r["f"] for r in data["sightlines"] if r["review"]]
    if flagged:
        print("Review impact framing with board.py --impacts at indices", flagged)
    from orbit import bake

    bake(project, t, parts, samples, tracks)
    if (
        t.get("strikes")
        or t.get("volleys")
        or any("expression" in a or a.get("streamers") for a in t["actors"])
        or any("resonance" in e for e in t.get("fx", []))
    ):
        from performance import report as performance_report

        audit = performance_report(t, samples, tracks)
        (project / "performance.json").write_text(json.dumps(audit, indent=2), encoding="utf8")
    (project / "replay.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
    return data


def write(project, video=None, destination=None, embed=False, before=None, orbit=True):
    meta = project / "replay.json"
    if not meta.exists():
        import bpy  # noqa: F401
        from effects import build
        from motion import sample

        t = json.loads((project / "take.json").read_text(encoding="utf8"))
        parts, _, samples = sample(t, t["rig"])
        data = analyze(project, t, parts, samples, build(t, t["rig"], samples))
    else:
        data = json.loads(meta.read_text(encoding="utf8"))
    if (project / "performance.json").is_file():
        perf = json.loads((project / "performance.json").read_text(encoding="utf8"))
        if perf["frames"] != len(data["pos"]) or perf["fps"] != data["fps"]:
            raise ValueError("The performance report and the replay need the same clock.")
        data["performance"] = perf
    data.pop("orbit", None)
    viewer = ""
    orbit_path = project / "orbit.json"
    if orbit and orbit_path.is_file():
        info = json.loads(orbit_path.read_text(encoding="utf8"))
        if (
            info.get("version") != 1
            or info.get("count") != len(data["pos"])
            or info.get("fps") != data["fps"]
        ):
            raise ValueError(
                "Orbit data must use this replay's frame count and clock. Rebuild the project."
            )
        data["orbit"] = info
        viewer = (Path(__file__).resolve().parents[1] / "assets" / "orbit.js").read_text(encoding="utf8")
    video = video or project / (
        "blocking.mp4"
        if (project / "blocking.mp4").is_file() and not (project / "film.mp4").is_file()
        else "film.mp4"
    )
    page = destination or video.with_suffix(".html")
    if not video.is_file() or video.suffix.lower() != ".mp4":
        raise ValueError("Choose the encoded MP4 for this take.")
    if page.suffix.lower() not in (".html", ".htm"):
        raise ValueError("Choose an HTML destination.")
    if page.exists():
        raise FileExistsError(f"Choose a new name for the replay page: {page}")

    def source(movie):
        uri = (
            "data:video/mp4;base64," + base64.b64encode(movie.read_bytes()).decode()
            if embed
            else quote(Path(os.path.relpath(movie.resolve(), page.parent.resolve())).as_posix())
        )
        return html.escape(uri, quote=True)

    if before and (
        not before.is_file() or before.suffix.lower() != ".mp4" or before.resolve() == video.resolve()
    ):
        raise ValueError("Choose a different MP4 on the same frame clock for the original.")
    w, h = data["size"]
    # Untrusted labels never enter raw markup or executable script strings.
    mapping = {
        "VIEWER": viewer,
        "DATA": json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace("<", r"\u003c"),
        "TITLE": html.escape(data["title"]),
        "RIG": html.escape(data["rig"]),
        "MEDIA": source(video),
        "ORIGINAL": source(before) if before else "",
        "VIDEO": html.escape(video.name),
        "W": str(int(w)),
        "H": str(int(h)),
        "LAST": str(len(data["pos"]) - 1),
        "SECS": f"{len(data['pos']) / data['fps']:.2f}",
        "FLASH": " Includes brief high-contrast impact frames." if data["flashes"] else "",
    }
    template = (Path(__file__).resolve().parents[1] / "assets" / "replay.html").read_text(encoding="utf8")
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(re.sub("__([A-Z]+)__", lambda m: mapping[m[1]], template), encoding="utf8")
    print(page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--no-orbit", action="store_true", help="Omit embedded 3D geometry")
    parser.add_argument("--before-video", type=Path, help="Optional original MP4 on the same frame clock")
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--embed",
        action="store_true",
        help="Include the MP4 for a single portable file",
    )
    a = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    write(a.project, a.video, a.out, a.embed, a.before_video, not a.no_orbit)
