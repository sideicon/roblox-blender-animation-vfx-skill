"""Staggered 3D volleys. The leading point owns flight, impact, traces and Foley."""

from math import cos, sin, pi, tau, isfinite, exp
from re import fullmatch

from mathutils import Vector
from beam import clamp, smooth
from impact import Tracks
from motion import aim, matrix, r6name, rot, tr

UP = Vector((0, 1, 0))
X = Vector((1, 0, 0))
DEFAULT = ["63EEFF", "FF3976", "FFF2C4", "E6A44D"]


def compile_volleys(t):
    actors = {a["id"] for a in t["actors"]}
    ids = {s["id"] for s in t.get("strikes", [])}
    marks = {m["name"] for m in t.get("marks", [])}
    options = {
        "actor",
        "id",
        "f",
        "release",
        "hit",
        "interval",
        "count",
        "part",
        "offset",
        "r6offset",
        "to",
        "target",
        "targetPart",
        "targetOffset",
        "targetR6Offset",
        "shape",
        "colors",
        "radius",
        "arc",
        "length",
        "sound",
        "db",
        "kick",
        "finish",
    }

    def vector(v):
        return (
            isinstance(v, (tuple, list))
            and len(v) == 3
            and all(type(x) in (int, float) and isfinite(x) for x in v)
        )

    for j, e in enumerate(t.get("volleys", [])):
        if not isinstance(e, dict) or set(e) - options:
            raise ValueError("Unknown volley option.")
        name = e.setdefault("id", f"Volley{j + 1}")
        if not isinstance(name, str) or not fullmatch(r"[a-zA-Z][a-zA-Z0-9]{0,17}", name) or name in ids:
            raise ValueError(
                "Use distinct volley IDs with a letter followed by up to 17 letters or digits."
            )
        ids.add(name)
        e.setdefault("actor", t["actors"][0]["id"])
        e.setdefault("part", "Head")
        e.setdefault("targetPart", "UpperTorso")
        e.setdefault("offset", [0, 0, 0])
        e.setdefault("targetOffset", [0, 0, 0])
        if (
            e["actor"] not in actors
            or ("target" in e) == ("to" in e)
            or ("target" in e and e["target"] not in actors)
        ):
            raise ValueError("Choose a volley owner and either one target actor or one world point.")
        if not all(
            vector(e[k]) for k in ("offset", "r6offset", "to", "targetOffset", "targetR6Offset") if k in e
        ):
            raise ValueError("Volley points and offsets need three finite coordinates.")
        if not all(isinstance(e[k], str) and e[k] for k in ("part", "targetPart")):
            raise ValueError("Use named volley joints.")
        if e.setdefault("shape", "blade") not in ("blade", "shard", "orb"):
            raise ValueError("Choose blade, shard or orb.")
        c = e.setdefault("colors", DEFAULT.copy())
        if (
            not isinstance(c, list)
            or len(c) != 4
            or any(not isinstance(x, str) or not fullmatch("[a-fA-F0-9]{6}", x) for x in c)
        ):
            raise ValueError("Use four RGB hex colors for light, dark, core and trim.")
        for k, x, a, b in (
            ("length", 2.6, 0.15, 24),
            ("radius", 4.1, 0.1, 50),
            ("arc", 2.4, -30, 30),
            ("db", -4, -50, 6),
            ("kick", 0, 0, 2),
        ):
            if type(e.setdefault(k, x)) not in (int, float) or not a <= e[k] <= b:
                raise ValueError(f"Check volley {k}, expected {a} through {b}.")
        count = e.setdefault("count", 6)
        interval = e.setdefault("interval", 3)
        if any(type(e.get(k)) is not int for k in ("f", "release", "hit", "count", "interval")) or not (
            1 <= count <= 24 and interval >= 1
        ):
            raise ValueError("Use integer frames, 1 to 24 shots and a positive interval.")
        last = e["hit"] + (count - 1) * interval
        if not 0 <= e["f"] < e["release"] < e["hit"] <= last < t["frames"]:
            raise ValueError("Check volley formation, release and final impact against the take.")
        if "finish" in e and (
            type(e["finish"]) is not int or not last + 3 <= e["finish"] < t["frames"] - 1
        ):
            raise ValueError(
                "Leave three frames after the volley for collapse and at least one after the finish."
            )
        if type(e.setdefault("sound", True)) is not bool:
            raise ValueError("Use true or false for volley sound.")
        for f, label in (
            [(e["release"], "Launch")]
            + [(e["hit"] + i * interval, f"Hit{i + 1}") for i in range(count)]
            + ([(e["finish"], "Finish")] if "finish" in e else [])
        ):
            tag = name + label
            if tag in marks:
                raise ValueError(f"Duplicate volley marker {tag}")
            t.setdefault("marks", []).append(dict(f=f, name=tag))
            marks.add(tag)
        t.setdefault("layers", []).append(
            dict(
                kind="salvo",
                id=name + "Ribbons",
                source=j,
                f=e["release"],
                end=min(t["frames"] - 1, last + 7),
                minTier=3,
                palette=list(zip(c, [2.8, 2.6, 4.0, 1.8])),
            )
        )


def anchor(e, rig, s, f, target=False):
    if target and "to" in e:
        return Vector(e["to"])
    part = e["targetPart" if target else "part"]
    offset = e["targetOffset" if target else "offset"]
    if rig == "R6":
        part = r6name(part)
        offset = e.get("targetR6Offset" if target else "r6offset", offset)
    body = s[f]["actors"][e["target" if target else "actor"]]["body"]
    if part not in body:
        raise ValueError(f"{e['id']} needs a valid {rig} joint, got {part}")
    return body[part] @ Vector(offset)


def axis(d):
    if d.length < 0.0001:
        raise ValueError("Separate the source and destination of the volley.")
    v = d.normalized()
    x = v.cross(UP if abs(v.y) < 0.98 else X).normalized()
    return x, x.cross(v), v


def path(t, e, samples, i):
    rig = t["rig"]
    release = e["release"] + e["interval"] * i
    hit = e["hit"] + e["interval"] * i
    goal = anchor(e, rig, samples, hit, True)
    origin = anchor(e, rig, samples, release)
    x, y, z = axis(goal - origin)
    # Alternate sides, filling in from the outer edge to keep the face clear.
    slot = i // 2 if not i % 2 else e["count"] - 1 - i // 2
    theta = pi * (0.045 + 0.91 * (slot + 0.5) / e["count"])
    radial = x * cos(theta) + y * sin(theta)
    offset = (radial - z * 0.26) * e["radius"]
    start = origin + offset
    bend = (radial * 0.8 + y * 0.37) * e["arc"]

    def at(f):
        form = smooth((f - e["f"] + 0.2) / max(1, e["release"] - e["f"]))
        if f <= release:
            p = anchor(e, rig, samples, f) + offset * (0.26 + 0.74 * form)
            tangent = goal - start + 4 * bend
        else:
            u = clamp((f - release) / (hit - release))
            u = u * (0.26 + 0.74 * u)
            p = start.lerp(goal, u) + 4 * u * (1 - u) * bend
            if f >= hit:
                p = goal
            tangent = goal - start + 4 * (1 - 2 * u) * bend
        direction = tangent.normalized() if tangent.length > 0.0001 else z
        return p, direction, form

    return release, hit, at


def tip(item, f):
    cf, size = item["keys"][f - item["start"]]
    return matrix(cf) @ Vector((0, 0, -size[2] * 0.5))


def tracks(t, samples):
    for e in t.get("volleys", []):
        b = Tracks(t, e["id"], e["actor"])
        c = e["colors"]
        for i in range(e["count"]):
            launch, hit, at = path(t, e, samples, i)
            color = c[i % 2]
            for f in range(e["f"], hit + 1):
                p, v, form = at(f)
                length = e["length"] * max(0.015, form) * (0.37 if e["shape"] == "orb" else 1)
                w = length * {"orb": 1, "shard": 0.29, "blade": 0.134}[e["shape"]]
                m = aim(p, p + v)
                b.add(
                    f"Tip{i}",
                    f,
                    m @ tr((0, 0, length * 0.5)),
                    [w, w, length],
                    color,
                    2.94,
                    "ball" if e["shape"] == "orb" else "gem",
                    orbitTip=True,
                )
                if e["shape"] == "blade":
                    b.add(
                        f"Guard{i}",
                        f,
                        m @ tr((0, 0, length)),
                        [length * 0.49, w * 0.76, w],
                        c[3],
                        1.84,
                        "gem",
                        2,
                        2,
                    )
                    b.add(
                        f"Hilt{i}",
                        f,
                        m @ tr((0, 0, length * 1.12)),
                        [w * 0.38, w * 0.38, length * 0.3],
                        c[2],
                        1.44,
                        "box",
                        2,
                        2,
                    )
                if launch <= f:
                    back = at(max(launch, f - 4))[0]
                    dist = (p - back).length
                    trail = aim((back + p) * 0.5, p) if dist > 0.001 else m
                    b.add(
                        f"Trace{i}",
                        f,
                        trail,
                        [0.095, 0.095, dist],
                        color,
                        2.68,
                        "gem",
                        2,
                        2,
                        trail=True,
                        studioProxy=any(d["id"] == e["id"] + "Ribbons" for d in t.get("layers", [])),
                    )
            contact, v, _ = at(hit)
            for age in range(7):
                f = hit + age
                u = age / 7
                r = 0.74 * (1 - u) ** 2
                b.add(f"Flash{i}", f, tr(contact), [1.47 * r] * 3, c[2], 3.5, "ball", light=True, spill=90)
                b.add(
                    f"Ring{i}",
                    f,
                    aim(contact, contact + v),
                    [0.61 + 3.88 * u] * 2 + [0.22 * r],
                    color,
                    2.84,
                    "hoop",
                    2,
                    2,
                )
                for k in range(5):
                    a = tau * k / 5 + i * 2.4
                    d = Vector((sin(a), cos(a), sin(a * 3))).normalized()
                    p = contact + d * (0.14 + u**0.56 * 2.5) - UP * u * u * 0.57
                    b.add(
                        f"Shard{i}_{k}",
                        f,
                        aim(p, p + d),
                        [0.13 * r, 0.088 * r, r * 1.65],
                        color,
                        2.62,
                        "gem",
                        3,
                        3,
                    )
        if "finish" in e:
            end = e["finish"]
            center = anchor(e, t["rig"], samples, end, True)
            last = e["hit"] + (e["count"] - 1) * e["interval"]
            for f in range(last, min(t["frames"], end + 21)):
                u = clamp((f - end) / 21)
                r = 1 - smooth((f - last) / (end - last))
                gain = (1 - u) ** 1.5
                for j in range(3):
                    diameter = 2 * (e["radius"] + j) * r if f < end else (0.85 + (16 + 3 * j) * u**0.6)
                    b.add(
                        f"Collapse{j}",
                        f,
                        tr(center) @ rot((j * 59 + f * 2, j * 37, 0)),
                        [diameter] * 2 + [0.3 * gain],
                        c[j],
                        2.7,
                        "hoop",
                        1 if not j else 2,
                        1 + j,
                    )
                if f >= end:
                    b.add("Flare", f, tr(center), [gain * 3.07] * 3, c[2], 4, "ball", light=True, spill=129)
                    b.add(
                        "Column",
                        f,
                        tr(center + UP * 5) @ rot((90, 0, 0)),
                        [2.7 * gain, 2.7 * gain, 22 * gain],
                        c[0],
                        3.3,
                        "shaft",
                        2,
                        1,
                    )
                    for j in range(18):
                        a = j * 2.4
                        d = Vector((sin(a), cos(a), sin(3 * a))).normalized()
                        p = center + d * (1 + 12 * u**0.7)
                        b.add(
                            f"Flare{j}",
                            f,
                            aim(p, p + d),
                            [gain * 0.28, gain * 0.19, 4 * gain],
                            c[j % 3],
                            2.8,
                            "gem",
                            3,
                            2 + j % 2,
                        )
        yield from b.tracks.values()


def sampler(d, t, tracks):
    e = t["volleys"][d["source"]]
    bank = [tracks[f"RX.{e['id']}.Tip{i}"] for i in range(e["count"])]

    def draw(mesh, f, gain):
        for i, item in enumerate(bank):
            hit = e["hit"] + e["interval"] * i
            first = e["release"] + e["interval"] * i
            pts = [tip(item, min(hit, max(first, f - j))) for j in range(8)]
            fade = clamp((hit + 7 - f) / 7) * clamp((f - first) / 2)
            widths = [gain * fade * (1 - j / 7) * 0.14 for j in range(8)]
            mesh.tube(pts, widths, i % 2)
            if t["detail"].get("vfx") == 4:
                # One fine counter-rotating flame following each sampled path.
                axis = (pts[0] - pts[-1]).normalized()
                side = axis.cross(UP if abs(axis.y) < 0.99 else X).normalized()
                normal = side.cross(axis)
                curls = [
                    p + (cos(f * 0.4 - j) * side + sin(f * 0.4 - j) * normal) * w * 1.72
                    for j, (p, w) in enumerate(zip(pts, widths))
                ]
                mesh.tube(curls, [w * 0.27 for w in widths], 2)

    return draw


def camera(t, samples):
    for e in t.get("volleys", []):
        if not e["kick"]:
            continue
        hits = [(e["hit"] + i * e["interval"], 1) for i in range(e["count"])]
        if "finish" in e:
            hits.append((e["finish"], 2))
        for f, weight in hits:
            for dt in range(min(7, len(samples) - f)):
                row = samples[f + dt]
                if dt and row["cut"]:
                    break
                gain = e["kick"] * weight * exp(-dt * 0.66)
                row["cam"] = (
                    row["cam"]
                    @ tr((0.047 * sin(f) * gain, 0.067 * cos(dt * 1.8) * gain, 0.13 * gain))
                    @ rot((0, 0, cos(dt * 1.69) * gain))
                )


def score(t, samples):
    from kinetic import pan

    for e in t["volleys"]:
        if not e["sound"]:
            continue

        def cue(tag, f, style, duration, level, db, point, pitch=1, route=None):
            if t["detail"].get("sfx", 3) < level:
                return
            item = dict(
                actor=e["actor"],
                name=e["id"] + "_" + tag,
                kind=style,
                f=f,
                duration=duration,
                db=db + e["db"],
                pitch=pitch,
                pan=pan(samples[f], point),
                dry=True,
            )
            if route:
                item["panKeys"] = route
            t.setdefault("sfx", []).append(item)

        for i in range(e["count"]):
            launch, hit, at = path(t, e, samples, i)
            p = at(hit)[0]
            route = [[f, pan(samples[f], at(f)[0])] for f in range(launch, hit + 1)]
            pitch = 0.87 + 0.32 * i / e["count"]
            cue(
                f"Flight{i}",
                launch,
                "swish",
                (hit - launch) / t["fps"],
                2,
                -12,
                at(launch)[0],
                pitch,
                route,
            )
            cue(
                f"Strike{i}",
                hit,
                "contact_steel" if e["shape"] == "blade" else "contact_ward",
                0.42,
                1,
                -8,
                p,
                pitch,
            )
            cue(f"Weight{i}", hit, "hit", 0.28, 3, -10, p, 1.2 - pitch * 0.32)
            cue(f"Chips{i}", hit, "debris", 0.24, 4, -16, p, pitch)
        if "finish" in e:
            f = e["finish"]
            p = anchor(e, t["rig"], samples, f, True)
            start = max(f - 7, hit)
            cue("Implode", start, "vacuum", (f - start - 1) / t["fps"], 2, -11, p, 0.69)
            cue("Nova", f, "cannon", 1.21, 1, -4, p, 0.78)
            cue("Echo", f, "aftershock", 1.44, 3, -9, p, 0.64)
            cue("Air", f, "pressure", 0.75, 4, -8, p, 0.76)


def measure(t, samples, bank, add, markers, audit):
    for e in t.get("volleys", []):
        remaining = [0.0] * len(samples)
        hits = []
        for i in range(e["count"]):
            start, f, at = path(t, e, samples, i)
            track = bank[f"RX.{e['id']}.Tip{i}"]
            goal = anchor(e, t["rig"], samples, f, True)
            err = (tip(track, f) - goal).length
            launch = (tip(track, start) - at(start)[0]).length
            if max(err, launch) > 0.00025:
                raise ValueError(f"Volley tip misses the anchor on {e['id']} shot {i + 1}")
            hits.append(dict(frame=f, tipError=round(err, 7), launchError=round(launch, 7)))
            for k in range(start, f + 1):
                remaining[k] = max(remaining[k], (tip(track, k) - goal).length)
            markers.append([f, f"{e['id']} · {i + 1}"])
        if "finish" in e:
            markers.append([e["finish"], e["id"] + " · Finish"])
        audit[e["id"]] = dict(impacts=hits)
        add(e["id"] + " farthest shot", "studs", remaining)
