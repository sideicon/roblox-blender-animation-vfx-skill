"""Contact-led staging. All poses and lenses are sampled once for Blender and Studio."""

import math
import re

from mathutils import Vector
from motion import rot, tr, r6name, reference


def clamp(x, a=0, b=1):
    return max(a, min(b, x))


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def vec(p):
    return [round(v, 6) for v in p]


def observation(actor, kind, name):
    probe = actor.get("probes", {}).get(name)
    if not probe:
        node = reference(kind)["sockets"].get(name)
        if not node:
            raise ValueError(f"{actor['id']} needs probe or socket {name}")
        return node[0], Vector(node[1])
    part, off = probe["part"], probe.get("offset", [0, 0, 0])
    if kind == "R6":
        part, off = r6name(part), probe.get("r6offset", off)
    return part, Vector(off)


def validate(t, actors):
    ids = set()
    for q in t["exchanges"]:
        name = q["id"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,20}", name) or name.lower() in ids:
            raise ValueError("Exchange IDs must be short, unique names.")
        ids.add(name.lower())
        f = q["f"]
        end = q.get("end", f)
        if type(f) != int or type(end) != int or not 0 <= f <= end < t["frames"]:
            raise ValueError(f"{name}: invalid event window.")
        if (
            q["actor"] not in actors
            or q.get("target", q["actor"]) not in actors
            or q.get("target") == q["actor"]
        ):
            raise ValueError(f"{name}: check the actor and target.")
        if q["kind"] not in ("blade", "shield", "body", "evade", "ground", "pulse"):
            raise ValueError(f"{name}: invalid exchange kind.")
        if q.get("reaction", "off") not in ("brace", "slip", "duck", "vault", "counter", "recoil", "off"):
            raise ValueError(f"{name}: unknown reaction.")
        if (
            q.get("reaction", "off") != "off" or q["kind"] in ("blade", "shield", "body", "evade")
        ) and "target" not in q:
            raise ValueError(f"{name}: choose a target.")
        if q.get("material", "steel") not in ("steel", "glass", "stone", "ward"):
            raise ValueError(f"{name}: material must be steel, glass, stone or ward.")
        if "side" in q and (type(q["side"]) != int or q["side"] not in (-1, 1)):
            raise ValueError(f"{name}: use -1 or 1 for side.")
        if "shards" in q and (type(q["shards"]) != int or not 0 <= q["shards"] <= 96):
            raise ValueError(f"{name}: shards must be an integer from 0 to 96.")
        if "colors" in q and (
            not isinstance(q["colors"], list)
            or len(q["colors"]) != 3
            or not all(isinstance(c, str) and re.fullmatch(r"[0-9A-Fa-f]{6}", c) for c in q["colors"])
        ):
            raise ValueError(f"{name}: supply three RGB hex colors.")
        if "weaponOwner" in q and q["weaponOwner"] not in (q["actor"], q.get("target")):
            raise ValueError(f"{name}: choose a participant as weaponOwner.")
        if "point" in q and (
            not isinstance(q["point"], list)
            or len(q["point"]) != 3
            or not all(type(x) in (int, float) and math.isfinite(x) for x in q["point"])
        ):
            raise ValueError(f"{name}: supply a finite 3D point.")
        for key, lo, hi in (
            ("weight", 0.1, 3),
            ("response", 0, 2),
            ("camera", 0, 2),
            ("shake", 0, 2),
            ("power", 0, 3),
        ):
            if key in q and (type(q[key]) not in (int, float) or not lo <= q[key] <= hi):
                raise ValueError(f"{name}: use {lo}..{hi} for {key}.")
        for key in ("lead", "tail"):
            if key in q and (type(q[key]) != int or q[key] < 1):
                raise ValueError(f"{name}: durations are positive frame counts.")


def turn_joint(record, layout, name, angles):
    """Rotate an existing joint and every descendant about the same rest pivot."""
    p = layout[name]
    parent = p["parent"]
    b = record["body"]
    joint = Vector(p["joint"])
    center = layout[parent]["center"] if parent in layout else (0, 0, 0)
    pivot = b[parent] @ tr(joint - Vector(center)) @ record["pose"][name]
    change = rot(angles)
    delta = pivot @ change @ pivot.inverted()
    record["pose"][name] = record["pose"][name] @ change
    changed = {name}
    for part, desc in layout.items():
        if part == name or desc["parent"] in changed:
            b[part] = delta @ b[part]
            changed.add(part)


def respond(t, parts, samples, q, trail, factor, protected):
    mode = q.get("reaction", "off")
    if mode == "off" or not q.get("response", 1):
        return []
    start = q["f"]
    stop = q.get("end", start)
    lead = q.get("lead", 8)
    tail = q.get("tail", 11)
    rig = t["rig"]
    torso = "UpperTorso" if rig == "R15" else "Torso"
    layout = {p["name"]: p for p in parts}
    target = q["target"]
    rows = []
    for i in range(max(0, start - lead), min(len(samples), stop + tail + 1)):
        if i in protected.get(target, set()):
            continue
        incoming = ease((i - start + lead) / lead)
        lag = clamp((i - stop) / tail)
        recovery = math.sin(math.pi * lag) ** 2
        preload = math.sin(math.pi * incoming) ** 2
        attention = incoming * (1 - ease(lag))
        if attention < 1e-6:
            continue
        rec = samples[i]["actors"][target]
        body = rec["body"]
        # Look a few samples ahead, taking the opponent's actual weapon travel into account.
        predicted = trail[min(len(trail) - 1, i + max(1, round(t["fps"] * 0.085)))]
        offset = body[torso].to_3x3().inverted() @ (predicted - body["Head"].translation)
        side = 1 if q.get("side", 1) > 0 else -1
        if "side" not in q:
            v = body[torso].to_3x3().inverted() @ (trail[start] - trail[max(0, start - 4)])
            side = -1 if v.x > 0 else 1
        sign = side
        # The closer the weapon, the more pronounced the evasive motion.
        strength = q.get("response", 1) * factor
        evade = attention * (0.50 + 0.50 * ease((8 - offset.length) / 6))
        pitch = yaw = roll = 0.0
        if mode == "duck":
            pitch, yaw, roll = -24 * evade, 9 * sign * evade, 13 * sign * evade
        elif mode == "slip":
            pitch, yaw, roll = 9 * evade, 18 * sign * evade, 19 * sign * evade
        elif mode == "vault":
            pitch, yaw, roll = -18 * attention, 11 * sign * attention, -10 * sign * attention
        elif mode == "brace":
            pitch, yaw, roll = (
                -9 * preload + 10 * recovery,
                sign * (9 * preload - 7 * recovery),
                sign * 5 * recovery,
            )
        elif mode == "counter":
            pitch, yaw, roll = (
                -7 * preload - 8 * recovery,
                sign * (-12 * preload + 14 * recovery),
                -sign * 5 * recovery,
            )
        elif mode == "recoil":
            pitch, yaw, roll = 17 * recovery, -sign * 22 * recovery, sign * 8 * recovery
        lean = Vector((pitch, yaw, roll)) * strength
        # R6 cannot bend at a waist without also disturbing the leg stance.
        if rig == "R15" and lean.length > 1e-5:
            turn_joint(rec, layout, torso, lean)
        else:
            lean = Vector()
        sight = body["Head"].to_3x3().inverted() @ (predicted - body["Head"].translation)
        look = Vector(
            (
                math.degrees(math.atan2(sight.y, math.hypot(sight.x, sight.z))),
                math.degrees(math.atan2(-sight.x, max(0.25, -sight.z))),
                0,
            )
        )
        gaze = Vector((clamp(look.x, -20, 20), clamp(look.y, -25, 25), 0)) * (
            attention * 0.42 * q.get("response", 1)
        )
        gaze.z = -0.55 * lean.z
        turn_joint(rec, layout, "Head", gaze)
        rows.append((i, lean.length, gaze.length))
    return rows


def direct(t, parts, samples):
    from contact import measure

    actors = {a["id"]: a for a in t["actors"]}
    validate(t, actors)
    protected = {}
    for q in t.get("expectedContacts", []) + t["exchanges"]:
        if q["kind"] in ("body", "blade", "shield"):
            for actor in (q["actor"], q["target"]):
                protected.setdefault(actor, set()).update(range(q["f"], q.get("end", q["f"]) + 1))
    hits = measure(t, parts, samples)
    for hit in hits:
        for actor in (hit["actor"], hit["target"]):
            protected.setdefault(actor, set()).add(hit["f"])
    histories = {}
    rows = []
    fps = t["fps"]
    for q in sorted(t["exchanges"], key=lambda e: e["f"]):
        who = q["actor"]
        name = q.get("probe", "RightGrip")
        if (who, name) not in histories:
            part, off = observation(actors[who], t["rig"], name)
            histories[who, name] = [s["actors"][who]["body"][part] @ off for s in samples]
        trail = histories[who, name]
        f = q["f"]
        lo = max(1, f - round(0.18 * fps))
        peak = max(
            (trail[i] - trail[i - 1] for i in range(lo, f + 1)), key=lambda v: v.length, default=Vector()
        )
        speed = peak.length * fps
        intensity = clamp((0.62 + 0.54 * ease(speed / 48)) * math.sqrt(q.get("weight", 1)), 0.48, 1.65)
        movement = []
        applied = 1.0
        rejected = []
        if q.get("reaction", "off") != "off":
            target = q["target"]
            begin = max(0, f - q.get("lead", 8))
            finish = min(len(samples), q.get("end", f) + q.get("tail", 11) + 1)
            saved = [
                (a, a["body"].copy(), a["pose"].copy())
                for a in (s["actors"][target] for s in samples[begin:finish])
            ]
            # Preserve authored contacts and back off the entire response, including recovery.
            # Per-frame attenuation would cause pops at the boundary of a miss.
            for applied in (1.0, 0.75, 0.5, 0.25, 0.0):
                trial = dict(q, response=q.get("response", 1) * applied)
                movement = respond(t, parts, samples, trial, trail, intensity, protected)
                collisions = [
                    movement[h["f"]][0]
                    for h in measure(t, parts, [samples[i] for i, _, _ in movement])
                    if target in (h["actor"], h["target"])
                ]
                if not collisions:
                    break
                rejected.extend(collisions)
                for a, b, p in saved:
                    a["body"], a["pose"] = b.copy(), p.copy()
        rows.append(
            dict(
                id=q["id"],
                f=f,
                end=q.get("end", f),
                kind=q["kind"],
                actor=who,
                probe=name,
                target=q.get("target"),
                material=q.get("material", "steel"),
                speed=round(speed, 4),
                direction=vec(peak.normalized()),
                strength=round(intensity, 4),
                reaction=q.get("reaction", "off"),
                responseFrames=len(movement),
                responseScale=applied,
                rejectedContacts=sorted(set(rejected)),
                maxTorsoDegrees=round(max((x[1] for x in movement), default=0), 3),
                maxGazeDegrees=round(max((x[2] for x in movement), default=0), 3),
            )
        )
    config = {q["id"]: q for q in t["exchanges"]}
    for r in rows:
        q = config[r["id"]]
        who = q["actor"]
        part, off = observation(actors[who], t["rig"], r["probe"])
        path = []
        for i in range(r["f"], r["end"] + 1):
            pt = samples[i]["actors"][who]["body"][part] @ off
            if q["kind"] in ("blade", "shield", "body", "evade"):
                duel = {who, q["target"]}
                contacts = [h for h in hits if h["f"] == i and {h["actor"], h["target"]} == duel]
                if q["kind"] == "evade":
                    if contacts:
                        raise ValueError(f"{r['id']}: planned evasion made contact at {i}")
                    pt = pt.lerp(samples[i]["actors"][q["target"]]["body"]["Head"].translation, 0.45)
                else:
                    matches = [
                        h
                        for h in contacts
                        if h["kind"] == q["kind"]
                        and (q["kind"] == "blade" or h["actor"] == q.get("weaponOwner", who))
                    ]
                    if len(matches) != 1:
                        raise ValueError(f"{r['id']}: missing or ambiguous {q['kind']} at {i}")
                    pt = Vector(matches[0]["point"])
            else:
                pt = Vector(q.get("point", pt))
                if q["kind"] == "ground":
                    pt.y = q.get("floor", 0) + 0.018
            path.append(vec(pt))
        r["path"] = path
    # Accumulate lens responses against the original camera. Never integrate shake over time.
    cameras(t, samples, rows, config)
    cuts = [0] + [i for i, v in enumerate(samples) if i and v["cut"]]
    shots = []
    for start, end in zip(cuts, cuts[1:] + [len(samples)]):
        shots.append(
            {
                "f": start,
                "end": end - 1,
                "events": [r["id"] for r in rows if r["f"] < end and r["end"] >= start],
                "verticalFov": [round(samples[j]["fov"], 3) for j in (start, end - 1)],
            }
        )
    samples[0]["direction"] = {"events": rows, "shots": shots}


def cameras(t, samples, rows, config):
    fps = t["fps"]
    aspect = t["size"][0] / t["size"][1]
    for r in rows:
        q = config[r["id"]]
        strength = q.get("camera", 0)
        first, last = r["f"], r["end"]
        pre = q.get("lead", 8)
        tail = q.get("tail", 11)
        lo = max(
            [i for i in range(max(0, first - pre), first + 1) if samples[i]["cut"]] + [max(0, first - pre)]
        )
        hi = next(
            (i - 1 for i in range(last + 1, min(len(samples), last + tail + 1)) if samples[i]["cut"]),
            min(len(samples) - 1, last + tail),
        )
        if strength:
            for i in range(lo, hi + 1):
                s = samples[i]
                view = s["cam"]
                focus = Vector(r["path"][clamp(i - first, 0, last - first)])
                local = view.inverted() @ focus
                if local.z >= -0.5:
                    continue
                u = ease((i - first + pre) / pre) * (1 - ease((i - last) / tail))
                age = (i - first) / fps
                shake = (math.exp(-age * 10) if age >= 0 else 0) * q.get("shake", 1) * r["strength"]
                h = math.tan(math.radians(s["fov"]) * 0.5)
                dx = math.atan2(local.x, -local.z)
                dy = math.atan2(local.y, -local.z)
                pan = clamp(math.degrees(dx), -13, 13)
                tilt = clamp(math.degrees(dy), -9, 9)
                gain = 0.32 * u * strength
                jaw = shake * strength
                angle = rot(
                    (
                        gain * tilt + 0.82 * jaw * math.cos(53 * age),
                        -gain * pan + 0.45 * jaw * math.sin(65 * age),
                        jaw * 1.38 * math.cos(31 * age),
                    )
                )
                s["cam"] = view @ tr((0, 0, -min(1.2, -local.z * 0.044) * u * strength)) @ angle
                s["fov"] = clamp(
                    math.degrees(2 * math.atan(h * (1 - 0.09 * u * strength + 0.039 * jaw))), 1, 120
                )
    for r in rows:
        r["onScreen"] = []
        r["screen"] = []
        for j, point in enumerate(r["path"]):
            i = r["f"] + j
            view = samples[i]
            p = view["cam"].inverted() @ Vector(point)
            height = max(0.0001, -p.z) * math.tan(math.radians(view["fov"]) / 2)
            u = 0.5 + 0.5 * p.x / (height * aspect)
            v = 0.5 - 0.5 * p.y / height
            r["screen"].append([round(u, 5), round(v, 5)])
            if p.z < 0 and 0 <= u <= 1 and 0 <= v <= 1:
                r["onScreen"].append(i)
