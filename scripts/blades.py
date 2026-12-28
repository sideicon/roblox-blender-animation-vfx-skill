"""Sweep a rigid cutting edge from two local endpoints, shared by Cycles, replay and Studio."""

from math import pi, sin

from armory import offsets


def stroke(name, actor, start, end, gear, side="Right", length=4, **kw):
    reach = gear["reach"]
    near = {
        "saber": 0.55,
        "knife": 0.55,
        "glaive": max(0.3, reach - 1.58),
        "spear": reach - 0.8,
        "axe": reach - 1.08,
        "maul": reach - 1.0,
    }.get(gear["name"], 0)
    height = {
        "saber": -0.123,
        "knife": -0.123,
        "glaive": -0.25,
        "axe": -0.98,
        "maul": -0.96,
    }.get(gear["name"], 0)
    y_tip = {"saber": -0.05, "knife": -0.05, "glaive": -0.09}.get(gear["name"], height)
    d = {
        "id": name,
        "kind": "blade",
        "actor": actor,
        "part": side + "Hand",
        "f": start,
        "end": end,
        "near": offsets(near, height),
        "far": offsets(reach, y_tip),
        "length": length,
        "minTier": 2,
        "protect": actor,
        "filaments": 2,
        "velocity": 0.37,
        "palette": [[gear["core"], 3.6], [gear["color"], 2.1], [gear["accent"], 1.75]],
    }
    d.update(kw)
    return d


def definition(d, take):
    import math

    from motion import r6name

    part = d["part"]
    rigid = take["rig"] == "R6"
    actor = d["actor"]
    if actor not in {a["id"] for a in take["actors"]}:
        raise ValueError("Unknown blade actor " + actor)
    key = "r6offset" if rigid else "offset"
    lo, hi = [d[n].get(key, d[n]["offset"]) for n in ("near", "far")]
    if (
        len(lo) != 3
        or len(hi) != 3
        or not all(math.isfinite(x) for x in (*lo, *hi))
        or math.dist(lo, hi) < 0.02
    ):
        raise ValueError("Use two distinct local 3D edge endpoints.")
    if not 0 <= d["f"] < d["end"] < take["frames"] or not 1 <= d.get("length", 4) <= 30:
        raise ValueError("Check the blade range and history length.")
    return {
        "id": d["id"],
        "actor": actor,
        "part": r6name(part) if rigid else part,
        "near": lo,
        "far": hi,
        "f": d["f"],
        "end": d["end"],
        "life": d.get("length", 4) / take["fps"],
        "core": d["palette"][0][0],
        "color": d["palette"][1][0],
        "speed": d.get("velocity", 0.37),
    }


def study(d, take, samples):
    from mathutils import Vector
    from motion import turn

    spec = definition(d, take)
    near, far = Vector(spec["near"]), Vector(spec["far"])
    frames = [s["actors"][spec["actor"]]["body"][spec["part"]] for s in samples]

    def at(ix):
        a = int(ix)
        b = min(len(frames) - 1, a + 1)
        u = ix - a
        hand = turn(frames[a], frames[b], u)
        hand.translation = frames[a].translation.lerp(frames[b].translation, u)
        return hand @ near, hand @ far

    return at


def sweep(d, f, mesh, at, amount, guard):
    # The newest cross-section is always the exact cutting edge. Only older rows taper.
    life = d.get("length", 4)
    count = life * 4
    pa, pb = at(max(d["f"], f - 1))
    a, b = at(f)
    speed = min(1, max((a - pa).length, (b - pb).length) / d.get("velocity", 0.37))
    rows, weights, bright, filaments = [], [], [], []
    strands = [[] for _ in range(d.get("filaments", 0))]
    for i in range(count + 1):
        age = i / count
        ix = max(d["f"], f - i * 0.25)
        start, tip = at(ix)
        axis = tip - start
        width = (1 - age) ** 0.81
        if i:
            width *= min(1, amount) * min(1, speed + age * 0.94)
            if guard:
                clearance = min(guard(start + axis * t) for t in (0.2, 0.4, 0.6, 0.8, 1))
                width *= 0.16 + 0.84 * clearance
        # Taper from the guard to the point rather than leaving a detached strip.
        rows.append([tip - axis * (k * width) for k in (1, 0.89, 0.20, 0.045, 0)])
        intensity = (1 - age) ** 1.6
        weights.extend(intensity * x for x in (0.18, 0.32, 0.59, 0.78, 0.96))
        bright.append(tip)
        filaments.append(0.022 * width * min(amount, speed))
        for j, line in enumerate(strands):
            line.append(tip - axis * (0.14 + 0.16 * j + 0.054 * sin(ix * 1.26 + pi * j)) * width)
    mesh.rows(rows, [2, 1, 1, 0])
    mesh.tube(bright, filaments, 0)
    for j, line in enumerate(strands):
        mesh.tube(line, [r * (0.65 - 0.043 * j) for r in filaments], j % 2)
    mesh.weights = weights + [1.0] * (len(mesh.points) - len(weights))


def shade(mesh, base):
    """Blend the emissive layers by history age. Never edit a shared palette material."""
    attr = mesh.attributes.new("BladeOpacity", "FLOAT", "POINT")
    attr.data.foreach_set("value", base.weights)
    for i, source in enumerate(list(mesh.materials)):
        mat = source.copy()
        mesh.materials[i] = mat
        graph = mat.node_tree
        out = next(n for n in graph.nodes if n.type == "OUTPUT_MATERIAL")
        surf = out.inputs["Surface"]
        original = surf.links[0].from_socket
        weight = graph.nodes.new("ShaderNodeAttribute")
        weight.attribute_name = "BladeOpacity"
        trans = graph.nodes.new("ShaderNodeBsdfTransparent")
        mix = graph.nodes.new("ShaderNodeMixShader")
        graph.links.new(weight.outputs["Fac"], mix.inputs[0])
        graph.links.new(trans.outputs[0], mix.inputs[1])
        graph.links.new(original, mix.inputs[2])
        graph.links.new(mix.outputs[0], surf)
