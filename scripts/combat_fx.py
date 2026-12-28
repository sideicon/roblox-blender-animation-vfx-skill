"""Editable cue sheets and speed-dependent accents for Combat study."""

from armory import offsets


def score(t):
    g = t["gear"]
    gear = g["name"]
    reach = g["reach"]
    actor = t["actors"][0]
    tip = actor["probes"]["tip"]
    impact = actor["probes"].get("edge", tip)
    hues = {k: g[k] for k in ("core", "color", "accent")}
    t.update(speedlines=[], accents=[])
    for j, b in enumerate(t["beats"]):
        tag = f"B{j + 1}"
        move = b["action"]
        evade = move in ("left", "right", "duck", "backstep")
        carry = move == "heave"
        weighted = gear in ("maul", "axe", "glaive")
        armed = gear not in ("none", "case")
        w = b["effort"]
        load, release, hit, hold, follow, end = (
            b[k] for k in ("load", "release", "contact", "holdEnd", "follow", "ready")
        )
        last = min(end, follow + 6)
        pitch = 1.22 - 0.55 * w

        def cue(
            name,
            kind,
            frame,
            duration,
            db,
            tier=1,
            pan=0,
            tune=1,
            *,
            tag=tag,
            pitch=pitch,
            **more,
        ):
            t["sfx"].append(
                dict(
                    name=tag + name,
                    kind=kind,
                    f=frame,
                    duration=duration,
                    db=db,
                    minTier=tier,
                    pitch=pitch * tune,
                    pan=pan,
                    dry=True,
                    **more,
                )
            )

        cue(
            "Prep",
            "cloth",
            b["start"],
            (load - b["start"] + 2) / t["fps"],
            -16,
            2,
            0.18,
        )
        cue(
            "Foot",
            "step",
            follow if evade else load,
            0.29,
            -12 if not evade else -8,
            1,
            -0.18,
        )
        cue("Sole", "scuff", follow if evade else load - 1, 0.26, -15, 3, -0.22)
        if g["burden"] > 0 or weighted or carry:
            cue("Gear", "rattle", load, 0.35, -16, 2, 0.27)
        if armed and not evade:
            cue("Draw", "steel", max(0, load - 3), 0.36, -16, 3, 0.32, 1.35)
        if move in ("block", "deflect", "bash"):
            boss = actor["probes"]["shield"]
            steel = g["shield"] == "buckler"
            cue(
                "ShieldAir",
                "swish",
                load,
                0.32,
                -11,
                1,
                0.16,
                0.77,
                followSpeed=dict(start=load, end=hit, **boss),
            )
            cue("Board", "board", hit, 0.47, -5, 1, -0.1, 1.36 if steel else 0.78)
            cue(
                "Boss",
                "steel",
                hit,
                0.71,
                -8 if steel else -15,
                2,
                0.19,
                1.21 if steel else 0.65,
            )
            cue("Strap", "rattle", hold + 1, 0.36, -15, 3, 0.18)
            cue(
                "Braced",
                "aftershock",
                hit,
                0.61,
                -11 if move == "block" else -14,
                4,
                0,
                0.74,
            )
            cue("Turn", "scuff", follow, 0.42, -15, 3, -0.17, 0.83)
            t["fx"].append(
                dict(
                    kind="ward",
                    **boss,
                    **hues,
                    f=hit,
                    end=last,
                    scale=0.82 if steel else 1.14,
                    minTier=2,
                )
            )
            t["fx"].append(
                dict(
                    kind="burst",
                    **boss,
                    **hues,
                    light=True,
                    f=hit,
                    end=last,
                    scale=0.39 if move == "deflect" else 0.49,
                    count=15,
                    minTier=3,
                )
            )
            if move == "bash":
                t["speedlines"].append([release, hold + 2])
            if move == "deflect":
                t["fx"].append(
                    dict(
                        kind="embers",
                        **actor["probes"]["rim"],
                        **hues,
                        scale=0.69,
                        f=release,
                        end=last,
                        emitEnd=follow,
                        minTier=3,
                    )
                )
            continue
        probe = {"part": "UpperTorso"} if evade else tip
        cue(
            "Swing",
            "cloth" if evade or carry else "swish",
            max(0, release - 2),
            0.375,
            -6 if not carry else -11,
            1,
            0.08,
            0.80 if weighted else 1.04,
            followSpeed=dict(start=load, end=hit if not carry else follow, **probe),
        )
        cue(
            "Return",
            "cloth",
            follow + 1,
            (end - follow - 1) / t["fps"],
            -16,
            2,
            -0.22,
            0.77,
        )
        if not evade and not carry:
            cue("Contact", "hit" if weighted or not armed else "crack", hit, 0.42, -5)
            cue(
                "Ring",
                "steel" if armed else "cloth",
                hit,
                0.60,
                -10,
                2,
                -0.09,
                0.70 if weighted else 1.03,
            )
            cue("Echo", "tail", hit + 2, 0.59, -12, 3, 0.12)
            cue("Vacuum", "vacuum", max(0, hit - 5), 0.21, -15, 4)
            cue("Thump", "aftershock", hit, 0.54, -10, 4, 0, 0.79)
            cue("Scatter", "debris", hit + 3, 0.43, -16, 4, -0.46)
        else:
            cue("Catch", "rattle" if carry else "scuff", follow, 0.28, -10, 2, 0.12)
            cue("Air", "rush", load, (follow - load + 2) / t["fps"], -13, 4, -0.23)
        if armed or g["burden"] > 0:
            cue("Settle", "rattle", end - 5, 0.23, -20, 4, 0.18, 1.25)
        if carry:
            continue
        if evade:
            # Silhouette echoes recede behind the current pose. No strike or hit sound on evasion.
            t["fx"].append(dict(kind="echo", f=load, end=last, **hues, minTier=4))
            for side in ("Right", "Left"):
                t["fx"].append(
                    dict(
                        kind="trail",
                        f=load,
                        end=follow + 1,
                        part=side + "Hand",
                        length=3,
                        scale=0.21,
                        **hues,
                        minTier=2,
                        velocity=0.5,
                    )
                )
            if move != "duck":
                t["fx"].append(
                    {
                        "kind": "debris",
                        "part": "LeftFoot" if move == "left" else "RightFoot",
                        "offset": [0, -0.13, 0],
                        "r6offset": [0, -0.91, 0],
                        "f": follow,
                        "end": end - 1,
                        "color": "8E6965",
                        "scale": 0.48,
                        "count": 14,
                        "minTier": 3,
                    }
                )
            continue
        t["speedlines"].append([release - 1, hold + 3])
        if move in ("smash", "parry"):
            t["accents"].append(hit)
        for n, d in enumerate((reach * 0.99, reach * 0.73, reach * 0.51) if armed else (0,)):
            p = offsets(d) if armed else tip
            t["fx"].append(
                dict(
                    kind="trail",
                    **p,
                    **hues,
                    scale=(0.40 - 0.095 * n) if armed else 0.58,
                    f=load,
                    end=last,
                    length=5 - n,
                    velocity=0.66,
                    minTier=n + 1,
                )
            )
        t["fx"].append(
            dict(
                kind="burst",
                f=hit,
                end=min(hit + 11, end),
                scale=(0.38 + 0.33 * w),
                light=True,
                r=[0, -40, 0],
                count=16,
                **hues,
                **impact,
                minTier=2,
            )
        )
        t["fx"].append(
            dict(
                kind="embers",
                f=load,
                end=last,
                emitEnd=follow,
                scale=0.65 + 0.55 * w,
                **hues,
                **impact,
                minTier=4,
            )
        )
        if move == "smash" and gear in ("axe", "maul"):
            t["fx"].append(
                dict(
                    kind="quake",
                    f=hit,
                    end=min(end, hit + 15),
                    count=24,
                    scale=1.11,
                    **hues,
                    **impact,
                    minTier=4,
                )
            )
            t["layers"].append(
                dict(
                    id=tag + "Fracture",
                    kind="fissures",
                    f=hit,
                    end=end,
                    actor=actor["id"],
                    socket="RightGrip",
                    **impact,
                    radius=3.6,
                    width=0.064,
                    grow=6,
                    count=10,
                    minTier=4,
                    palette=[[g["color"], 3.5], [g["core"], 2.5], ["130A20", 0]],
                    gain=[[hit, 0.32], [hit + 3, 1.1], [hit + 11, 0.59], [end, 0]],
                )
            )
            cue("Foundation", "aftershock", hit + 3, 0.85, -11, 4, 0.18, 0.68)
        if weighted:
            t["fx"].append(
                dict(
                    kind="debris",
                    f=hit,
                    end=min(end, hit + 17),
                    count=25,
                    color="553746",
                    scale=0.98,
                    **impact,
                    minTier=3,
                )
            )
        if armed:
            from blades import stroke

            t["layers"].append(
                stroke(
                    tag + "Blade",
                    actor["id"],
                    load,
                    last,
                    g,
                    length=3 if move in ("thrust", "parry") else 4,
                    gain=[
                        [load, 0],
                        [release, 0.84],
                        [hit, 1],
                        [follow, 0.68],
                        [last, 0],
                    ],
                )
            )
            continue
        # An unarmed stroke uses one wrist ribbon. Blades use the rigid sweep above.
        t["layers"].append(
            dict(
                id=tag + "Stroke0",
                kind="ribbon",
                actor=actor["id"],
                socket="RightGrip",
                **offsets(0),
                axis=[1, 0, 0],
                r6axis=[1, 0, 0],
                width=0.31,
                length=4,
                smoothPath=True,
                f=load,
                end=last,
                palette=[[g["core"], 3.3], [g["color"], 1.65], ["282370", 1.05]],
                gain=[[load, 0], [release, 0.60], [hit, 1], [follow, 0.76], [last, 0]],
                minTier=3,
                filaments=3,
                velocity=0.6,
                protect=actor["id"],
            )
        )


def sync(t, samples):
    """Place the center of the whoosh on the fastest measured frame. Leave impact cues pinned."""
    from mathutils import Vector
    from motion import r6name

    for cue in t.get("sfx", []):
        d = cue.pop("followSpeed", None)
        if not d:
            continue
        actor = cue.get("actor", t["actors"][0]["id"])
        part = d.get("part", "RightHand")
        off = d.get("offset", [0, 0, 0])
        if t["rig"] == "R6":
            part, off = r6name(part), d.get("r6offset", off)

        def at(f, actor=actor, part=part, off=off):
            return samples[f]["actors"][actor]["body"][part] @ Vector(off)

        if not 0 <= d["start"] < d["end"] < len(samples):
            raise ValueError("Sound tracking needs a valid motion interval.")
        speed, f = max(
            ((at(i) - at(i - 1)).length * t["fps"], i) for i in range(d["start"] + 1, d["end"] + 1)
        )
        cue["f"] = max(0, f - round(cue["duration"] * t["fps"] * 0.56))
        cue["peak"] = (f - cue["f"]) / (cue["duration"] * t["fps"])
        cue["pitch"] *= 0.84 + min(0.48, speed / 150)
        cue["db"] -= max(0, 5 - speed * 0.30)
        cue["peakFrame"] = f
