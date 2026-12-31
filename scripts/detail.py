"""Compile an artistic brief once. Performance limits are independent of creative tiers."""

import re
from copy import deepcopy

TIERS = ("Core", "Action", "Cinematic", "Showcase")
PROFILES = ("full", "balanced", "mobile", "auto")
CHANNELS = ("animation", "vfx", "sfx")
SEGMENTS = {"arc": (8, 12, 16), "hoop": (12, 18, 28), "spiral": (14, 22, 31)}


def arguments(parser):
    for name in ("tier", *(f"{c}-tier" for c in CHANNELS)):
        parser.add_argument(
            "--" + name,
            type=int,
            choices=range(1, 5),
            help="1 Core, 2 Action, 3 Cinematic, 4 Showcase",
        )
    parser.add_argument(
        "--optimize",
        nargs="?",
        const="balanced",
        choices=PROFILES,
        help="Reduce export cost, or use auto to adapt at playback",
    )
    parser.add_argument(
        "--secondary",
        choices=("off", "idle", "guard", "move", "attack", "auto"),
        help="Layer joint motion over the original keys",
    )


def level(n):
    if type(n) is not int or n not in range(1, 5):
        raise ValueError("Use an integer tier from 1 to 4")
    return n


def compile_take(source, args):
    t = deepcopy(source)
    if t.get("_compiled"):
        if any(
            [
                args.tier,
                args.optimize,
                args.secondary,
                *(getattr(args, c + "_tier") for c in CHANNELS),
            ]
        ):
            raise ValueError("Change settings on source.json, not on an already compiled take.")
        return t
    settings = t.get("detail", {})
    if type(settings) is int:
        settings = {"tier": settings}
    if not isinstance(settings, dict) or set(settings) - set(CHANNELS) - {"tier"}:
        raise ValueError("Use detail.tier or detail.animation, detail.vfx and detail.sfx.")
    resolved = {}
    for c in CHANNELS:
        value = getattr(args, c + "_tier") or args.tier or settings.get(c, settings.get("tier"))
        if value is not None:
            resolved[c] = level(value)
    t["detail"] = resolved
    profile = args.optimize or t.get("optimize", "full")
    if profile not in PROFILES:
        raise ValueError("Unknown optimization profile.")
    t["optimize"] = profile
    t["_compiled"] = True
    for a in t["actors"]:
        if args.secondary:
            previous = a.get("secondary", {})
            a["secondary"] = (
                {k: v for k, v in previous.items() if k != "changes"} if isinstance(previous, dict) else {}
            )
            a["secondary"]["mode"] = args.secondary
        if any("minTier" in k for k in a["keys"]):
            a["keys"] = [k for k in a["keys"] if level(k.get("minTier", 1)) <= resolved.get("animation", 3)]
    if t.get("sfx"):
        t["sfx"] = sound_layers(t, resolved.get("sfx"))
    v = resolved.get("vfx")
    disabled = {
        f"{i:02}." for i, e in enumerate(t.get("fx", []), 1) if level(e.get("minTier", 1)) > (v or 3)
    }
    if v in (1, 2):
        for k in ("flow", "ripples", "accents", "speedlines"):
            t.pop(k, None)
    if v == 4:
        showcase(t)
    if t.get("strikes"):
        from kinetic import compile_strikes

        compile_strikes(t)
    if t.get("volleys"):
        from volley import compile_volleys

        compile_volleys(t)
    if any("resonance" in e for e in t.get("fx", [])):
        from resonance import compile_fields

        compile_fields(t)
    layers = []
    for d in t.get("layers", []):
        if level(d.get("minTier", 3)) > (v or 3) or d.get("track", "").startswith(tuple(disabled)):
            continue
        kind = d["kind"]
        scale = (1.45 if v == 4 else 1) * {"balanced": 0.65, "mobile": 0.33}.get(profile, 1)
        if kind in ("ribbon", "blade"):
            if v != 4 or profile == "mobile":
                d.pop("filaments", None)
            elif profile == "balanced" and "filaments" in d:
                d["filaments"] = 1
            if scale != 1:
                d["length"] = max(2, round(d.get("length", 6) * scale))
        elif kind not in (
            "dial",
            "rupture",
            "pressure",
            "mantle",
            "breaker",
            "conduit",
            "nova",
            "coil",
            "gauntlet",
            "slipstream",
            "paving",
            "salvo",
        ):
            defaults = {"arcs": 4, "fissures": 9, "wake": 86, "splash": 86}
            if scale != 1:
                d["count"] = max(1, round(d.get("count", defaults.get(kind, 86)) * scale))
        layers.append(d)
    t["layers"] = layers
    if profile in ("mobile", "balanced"):
        t["lineCount"] = 12 if profile == "mobile" else 25
        if profile == "mobile":
            t.pop("ripples", None)
    return t


def sound_layers(t, tier):
    cues = []
    beats = set()
    for i, c in enumerate(t["sfx"]):
        kind = c.get("kind")
        floor = 3
        if "file" in c or kind in (
            "step",
            "hit",
            "cannon",
            "charge",
            "reactor",
            "collapse",
        ):
            floor = 1
        elif kind in (
            "crack",
            "lock",
            "jet",
            "vacuum",
            "pass",
            "aftershock",
            "tail",
        ) or (kind == "rush" and c.get("db", -6) >= -13):
            floor = 2
        if level(c.get("minTier", floor)) > (tier or 3):
            continue
        if tier:
            c["_seed"] = i
        cues.append(c)
        if (
            not tier
            or tier < 2
            or (tier < 4 and len(t["sfx"]) > 3)
            or "file" in c
            or c.get("dry")
            or kind not in ("cannon", "hit", "charge", "reactor", "step")
        ):
            continue
        stamp = (c.get("actor"), c["f"])
        if stamp in beats:
            continue
        beats.add(stamp)
        if kind == "step":
            stack = [("scuff", "debris", 0.04, 0.21, -23, 1.65, 0.18)]
        elif kind in ("charge", "reactor"):
            stack = [
                ("filament", "static", 0.06, c["duration"] * 0.78, -19, 1.32, -0.49),
                ("inflow", "rush", 0, c["duration"], -19, 0.74, 0.42),
            ]
        else:
            stack = [
                ("draw", "vacuum", -0.24, 0.24, -14, 1, 0),
                ("weight", "aftershock", 0, 0.73, -10, 0.76, 0),
                ("slap", "crack", 0.086, 0.21, -14, 0.74, 0.54),
                ("scatter", "debris", 0.15, 0.56, -17, 1.35, -0.47),
                ("space", "tail", 0.24, 0.91, -16, 0.63, 0.23),
            ]
        if len(t["sfx"]) <= 3:
            # Supply intermediate tiers when the take contains only dry sync effects.
            if kind == "step":
                stack = [
                    ("sole", "rush", -0.083, 0.14, -21, 1.83, -0.13),
                    ("contact", "crack", 0, 0.082, -23, 1.14, 0.12),
                    *stack,
                ]
            if kind in ("charge", "reactor"):
                stack.append(
                    (
                        "whip",
                        "pass",
                        c["duration"] * 0.67,
                        c["duration"] * 0.42,
                        -18,
                        1.42,
                        0.25,
                    )
                )
            if tier == 2:
                stack = stack[:1]
            if tier == 3:
                stack = stack[:2]
        for tag, sound, delay, length, gain, pitch, pan in stack:
            f = c["f"] + round(delay * t["fps"])
            if f < 0 and tag == "draw":
                f = c["f"]
                sound, tag, delay, length, gain = "crack", "snap", 0, 0.13, -13
            if f < 0 and tag == "sole":
                f = 0
            if 0 <= f < t["frames"]:
                extra = {
                    "name": f"Extra{i}_{tag}",
                    "kind": sound,
                    "f": f,
                    "duration": max(length, 0.03),
                    "db": gain,
                    "pitch": pitch,
                    "pan": pan,
                    "_seed": 10000 + len(cues),
                }
                if c.get("actor"):
                    extra["actor"] = c["actor"]
                cues.append(extra)
    # Preserve at least one authored cue if all default layers were quiet Foley.
    if not cues:
        candidates = [c for c in t["sfx"] if "minTier" not in c]
        if candidates:
            cues = [max(candidates, key=lambda c: c.get("db", -6))]
    return cues


def showcase(t):
    """Supplement the authored cues, never move the camera or change timing."""
    hits = set()
    for i, e in enumerate(t.get("fx", []), 1):
        kind = e["kind"]
        actor = e.get("actor", t["actors"][0]["id"])
        if kind in ("burst", "beam", "bolt"):
            hit = e["hit"] if kind == "beam" else e["end"] if kind == "bolt" else e["f"]
            hits.add(hit)
        if kind == "beam":
            hits.update((e["fire"], e["boost"]))
            t["flow"] = True
        if kind == "burst":
            end = min(e["f"] + 5, e["end"])
            if end > e["f"]:
                t.setdefault("layers", []).append(
                    {
                        "id": f"Discharge{i}",
                        "kind": "arcs",
                        "track": f"{i:02}.burst.flash",
                        "f": e["f"],
                        "end": min(end, e["f"] + int((e["end"] - e["f"]) * 0.489)),
                        "protect": actor,
                        "radius": 2.1 * e.get("scale", 1),
                        "count": 4,
                        "width": 0.027,
                        "gain": [[e["f"], 1], [end, 0]],
                    }
                )
                if t["layers"][-1]["end"] <= e["f"]:
                    t["layers"].pop()
        if kind in ("charge", "beam"):
            track = f"{i:02}." + ("charge.spark" if kind == "charge" else "beam.heart")
            if not any(d.get("track") == track for d in t.get("layers", [])):
                t.setdefault("layers", []).append(
                    {
                        "id": f"Voltage{i}",
                        "kind": "arcs",
                        "track": track,
                        "f": e["f"],
                        "end": e.get("fire", e["end"]),
                        "radius": 1.3,
                        "width": 0.03,
                        "count": 4,
                        "protect": actor,
                    }
                )
    if not hits and any(e["kind"] == "trail" for e in t.get("fx", [])):
        e = next(e for e in t["fx"] if e["kind"] == "trail")
        t.setdefault("speedlines", [[e["f"], e["end"]]])
    if hits:
        t.setdefault(
            "speedlines",
            [[max(0, f - 3), min(t["frames"] - 1, f + 5)] for f in sorted(hits)],
        )
        t.setdefault("accents", sorted(hits))
        t.setdefault("bloom", 0.68)


def ranks(d):
    if "budget" in d:
        return d["budget"]
    # Never break up segmented hoops, arcs, or wind streamers.
    _, style, name = d["name"].split(".", 2)
    label = re.sub(r"[-\d.]+$", "", name)
    j = int(re.search(r"\d+$", name)[0]) if name[-1].isdigit() else 0
    if style == "beam" and name.startswith(("filament", "bow", "iris")):
        # Keep each current unbroken even when the client falls back to balanced.
        return 4, 2 if name.startswith(("filament0", "bow0")) else 3
    if style == "silk":
        return 2, 1
    if style == "bind" and name in ("ember", "glint0"):
        return 1, 1
    if style == "beam" and name.startswith("flash"):
        return (2 if j % 3 == 0 else 3, 1 if j % 6 == 0 else 2 if j % 2 == 0 else 3)
    if label in {
        "spark",
        "flash",
        "heart",
        "leader",
        "core",
        "impact",
        "ball",
        "tail",
        "seal",
        "amber",
    }:
        return (1, 1)
    if label == "streak" and style == "trail":
        return (1 if j < 2 else 2, 1 if j < 4 else 2)
    if label in {"orbit", "wave", "halo"}:
        return (3 if label == "halo" else 2, 3 if label == "halo" else 2)
    if label.startswith(("arc", "streamer")):
        return (3, 3 if label.startswith("arc") else 2)
    if label in {"rune", "flare", "flares"}:
        return (2, 2)
    if label in {
        "edge",
        "band",
        "dust",
        "surf",
        "wake",
        "lock",
        "muzzle",
        "twist",
        "field",
        "shock",
    }:
        return (
            2 if j == 0 else 3,
            1 if j == 0 and label in ("field", "muzzle", "shock") else 2 if j < 2 else 3,
        )
    if label == "echo":
        return (4, 3)
    if label == "ember":
        return (4, 2 if j % 4 == 0 else 3)
    if label in {"crown", "shear", "comet"}:
        return (4, 1 if j % 4 == 0 else 2 if j % 2 == 0 else 3)
    tier = 1 if label in ("ray", "chip") and j % 5 == 0 else 2 if j % 2 == 0 else 3
    return tier, 1 if j % 4 == 0 else 2 if j % 2 == 0 else 3


def trim(t, tracks):
    v = t.get("detail", {}).get("vfx", 3)
    profile = t.get("optimize", "full")
    cap = {"mobile": 1, "balanced": 2}.get(profile, 3)
    anchors = {d["track"] for d in t.get("layers", []) if "track" in d}
    chosen = []
    for d in tracks:
        tier, cost = ranks(d)
        if d["name"] in anchors:
            tier, cost = 1, 1
        if tier <= v:
            d["quality"] = cost
            if cost <= cap:
                chosen.append(d)
    return chosen


def stats(tracks, n, cap):
    active = [0] * n
    objects = keys = total = 0
    for d in tracks:
        if d.get("quality", 1) > cap:
            continue
        count = 1 + SEGMENTS.get(d["shape"], (0, 0, 0))[cap - 1]
        objects += count
        total += 1
        keys += len(d["keys"])
        for i in range(d["start"], d["start"] + len(d["keys"])):
            active[i] += count
    return {
        "tracks": total,
        "transformKeys": keys,
        "studioFXParts": objects,
        "peakActiveFXParts": max(active),
    }
