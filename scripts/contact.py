"""Measure opposing rigid props and body boxes in sampled world space. No simulated damage."""

from itertools import chain, combinations, groupby

from mathutils import Vector
from motion import r6name, rot, tr


def box(m, size, name, role):
    radii = Vector(size) * 0.5
    return m.translation, tuple(m.to_3x3().col), radii, radii.length, name, role


def overlap(ba, bb):
    """Separating-axis overlap of oriented boxes, in studs. Bound rounded or tapered parts conservatively."""
    a, x, r, ra, *_ = ba
    b, y, s, rb, *_ = bb
    d = b - a
    if d.length > ra + rb:
        return 0
    depth = 1e6
    axes = x + y
    dims = tuple(r) + tuple(s)
    for n in chain(axes, (u.cross(v) for u in x for v in y)):
        if n.length < 0.00001:
            continue
        n = n.normalized()
        q = sum(abs(n.dot(axis)) * radius for axis, radius in zip(axes, dims)) - abs(n.dot(d))
        if q < 0.00001:
            return 0
        depth = min(depth, q)
    return round(depth, 5)


def geometry(actor, rig, body, parts):
    gear = []
    other = []
    for d in actor.get("extras", []):
        if d.get("rig", rig) != rig:
            continue
        p = d.get("r6p", d["p"]) if rig == "R6" else d["p"]
        name = r6name(d["part"]) if rig == "R6" else d["part"]
        m = body[name] @ tr(p) @ rot(d.get("r", [0, 0, 0]))
        role = d.get("role", "outfit")
        (gear if role == "weapon" else other).append(box(m, d["size"], d["name"], role))
    for p in parts:
        other.append(box(body[p["name"]], p["size"], p["name"], "body"))
    return gear, other


def measure(take, parts, samples):
    actors = take["actors"]
    rig = take["rig"]
    results = []
    if len(actors) < 2:
        return results
    for f, frame in enumerate(samples):
        shapes = {a["id"]: geometry(a, rig, frame["actors"][a["id"]]["body"], parts) for a in actors}
        for a, b in combinations(shapes, 2):
            for actor, target, duel in ((a, b, True), (a, b, False), (b, a, False)):
                deepest = {}
                for w in shapes[actor][0]:
                    for part in shapes[target][0 if duel else 1]:
                        role = "blade" if duel else "shield" if part[-1] == "shield" else "body"
                        depth = overlap(w, part)
                        if depth > deepest.get(role, {}).get("depth", 0):
                            # Use the closest point of the attacking box to the opposing part's center.
                            c, axes, radii = w[:3]
                            delta = part[0] - c
                            p = c.copy()
                            for axis, radius in zip(axes, radii):
                                p += axis * max(-radius, min(radius, axis.dot(delta)))
                            deepest[role] = {
                                "f": f,
                                "actor": actor,
                                "target": target,
                                "kind": role,
                                "depth": depth,
                                "weapon": w[-2],
                                "part": part[-2],
                                "point": [round(x, 5) for x in p],
                            }
                results.extend(deepest.values())
    return results


def intervals(frames):
    for _, group in groupby(enumerate(sorted(set(frames))), lambda pair: pair[1] - pair[0]):
        ids = [f for _, f in group]
        yield [ids[0], ids[-1]]


def lens_crossings(take, samples):
    """Find close props that fill the center ray before the intended subject appears."""
    from framing import intersects
    from mathutils import Vector

    rig = take["rig"]
    props = []
    for a in take["actors"]:
        for d in a.get("extras", []):
            if d.get("rig", rig) != rig or d.get("role") not in ("weapon", "load", "shield"):
                continue
            part = r6name(d["part"]) if rig == "R6" else d["part"]
            pos = d.get("r6p", d["p"]) if rig == "R6" else d["p"]
            props.append(
                (
                    a["id"],
                    part,
                    d["name"],
                    (tr(pos) @ rot(d.get("r", [0, 0, 0]))).inverted(),
                    Vector(d["size"]) * 0.5,
                )
            )
    for f, s in enumerate(samples):
        start = s["cam"].translation
        end = s["cam"] @ Vector((0, 0, -1.75))
        for who, part, label, inv, r in props:
            m = inv @ s["actors"][who]["body"][part].inverted()
            if intersects(m @ start, m @ end, r):
                yield {"f": f, "actor": who, "part": label}
                break


def report(take, parts, samples):
    results = measure(take, parts, samples)

    def key(a, b, k):
        return (min(a, b), max(a, b), k) if k == "blade" else (a, b, k)

    found = {(r["f"], *key(r["actor"], r["target"], r["kind"])) for r in results}
    expected = set()
    for event in take.get("expectedContacts", []):
        a, b, kind = event["actor"], event["target"], event["kind"]
        if (
            not 0 <= event["f"] <= event["end"] < take["frames"]
            or kind not in ("blade", "shield", "body")
            or a == b
        ):
            raise ValueError("Invalid contact window.")
        if not {a, b}.issubset({actor["id"] for actor in take["actors"]}):
            raise ValueError("Unknown contact actor.")
        expected.update((f, *key(a, b, kind)) for f in range(event["f"], event["end"] + 1))
    out = {
        "samples": len(samples),
        "hits": results,
        "nearCamera": list(lens_crossings(take, samples)),
        "windows": {
            k: list(intervals(r["f"] for r in results if r["kind"] == k))
            for k in ("blade", "shield", "body")
        },
    }
    if "expectedContacts" in take:
        out.update(missing=sorted(expected - found), unexpected=sorted(found - expected))
    return out
