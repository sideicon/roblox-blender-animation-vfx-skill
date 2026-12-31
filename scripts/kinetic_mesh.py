"""Swept 3D pressure, segmented gauntlet and ground response. No camera billboards."""

from math import pi, tau, sin, cos
from mathutils import Vector
from beam import clamp, smooth, eye_guard
from motion import tr, rot, aim, reference
from kinetic import path, flight, ground, axes, distance, wave


def meshbox(mesh, m, p, size, slot, edge=None, bevel=0.18):
    # Octagonal sections keep silhouettes legible even on unlit surfaces.
    x, y, z = [q * 0.5 for q in size]
    ring = [
        (-1, -1 + bevel),
        (-1 + bevel, -1),
        (1 - bevel, -1),
        (1, -1 + bevel),
        (1, 1 - bevel),
        (1 - bevel, 1),
        (-1 + bevel, 1),
        (-1, 1 - bevel),
    ]
    lip = edge if edge is not None else slot

    def row(w, d):
        return [m @ Vector((p[0] + a * x * w, p[1] + b * y * w, p[2] + d * z)) for a, b in ring]

    rows = [row(0.82, -1), row(1, -0.78), row(1, 0.78), row(0.82, 1)]
    for j, c in enumerate([lip, slot, lip]):
        mesh.rows(rows[j : j + 2], [c], True)
    for r in (rows[0][::-1], rows[-1]):
        start = len(mesh.points)
        mesh.points.extend(r)
        mesh.faces.append(tuple(range(start, start + 8)))
        mesh.slots.append(slot)


def strip(mesh, m, g, angle, span, start, end, ra, rb, width, slot, segments=28, twist=0, mask=None):
    rows = []
    for i in range(segments + 1):
        u = i / segments
        a = angle + span * u
        radial = Vector((cos(a), sin(a), 0))
        z = start + (end - start) * u + 0.12 * twist * sin(4 * pi * u)
        r = ra + (rb - ra) * u + twist * 0.19 * sin(3 * pi * u)
        mid = m @ ((radial * r + Vector((0, 0, z))) * g)
        w = width * max(0, sin(pi * u)) ** 0.53 * g
        if mask:
            w *= mask(mid)
        x = m.to_3x3() @ (radial * w)
        y = m.to_3x3() @ Vector((0, 0, w * 0.68))
        rows.append([mid + x, mid + y, mid - x, mid - y])
    mesh.rows(rows, [slot, slot, slot, 3 if slot == 2 else slot], True)


def glove(mesh, m, r, u, form, amount, hand):
    def panel(pos, size, slot, edge=None, spin=(0, 0, 0)):
        base = m @ tr(Vector(pos) * r) @ rot(spin)
        meshbox(mesh, base, (0, 0, 0), Vector(size) * r, slot, edge)

    if form == "fist":
        # Wrist, metacarpal block, four knuckle shells and inward folded digits.
        panel((0, 0, 0.48), (1.13, 0.97, 1.55), 0, 2)
        panel((0, 0.02, -0.14), (1.55, 1.03, 1.14), 1, 3)
        panel((0, 0.54, -0.04), (1.39, 0.12, 0.96), 0, 2)
        for i in range(4):
            x = (i - 1.5) * 0.395
            l = 1 - 0.16 * (abs(i - 1.25) / 1.75) ** 2
            shift = 0.05 * sin(13 * u + 2 * i) * (1 - smooth(u / 0.29))
            panel((x, 0.232, -0.75 * l + shift), (0.387, 0.72 * l, 0.64), 1, 3, (12, 0, 0))
            panel((x, 0.273, -1.073 * l + shift), (0.275, 0.37 * l, 0.08), 4, 5, (12, 0, 0))
            panel((x, -0.34, -0.74 * l + shift), (0.38, 0.61, 0.48), 2, 0, (-18, 0, 0))
            panel((x, -0.558, -0.293 * l + shift), (0.36, 0.275, 0.57), 0, 3, (-13, 0, 0))
            panel((x, 0.602, -0.138), (0.143, 0.07, 1.16), 3, 2)
            panel((x, 0.46, -0.717 * l), (0.098, 0.13, 0.66), 4, 3, (10, 0, 0))
        panel((hand * 0.78, -0.2, -0.12), (0.42, 0.56, 0.74), 1, 5, (-40, 14 * hand, 0))
        panel((hand * 0.49, -0.658, -0.38), (0.89, 0.32, 0.46), 2, 4, (0, -15 * hand, -17 * hand))
        for sign in (-1, 1):
            panel((0.783 * sign, 0.17, -0.08), (0.105, 0.43, 0.65), 0, 2, (14, 0, 0))
            for k in range(3):
                panel((0.846 * sign, 0.17, 0.123 - k * 0.18), (0.038, 0.31, 0.074), 5, 4, (27, 0, 0))
        for z, w, c in ((0.57, 1.37, 5), (0.72, 1.43, 0), (1.04, 1.35, 3), (1.2, 1.24, 1)):
            panel((0, 0, z), (w, 0.89 * w, 0.18 if c else 0.33), c, 4 if c == 5 else 2)
        for sign in (-1, 1):
            # Pointed armor fins behind the cuff.
            for k in range(3):
                basis = m @ rot((0, 0, sign * (k * 34 + 56)))
                pts = [
                    basis @ (Vector((0, 0.58 + 0.48 * j / 9, 0.75 + (1.17 - k * 0.27) * j / 9)) * r)
                    for j in range(10)
                ]
                mesh.tube(pts, [r * 0.14 * (1 - j / 9) for j in range(10)], 2 if k else 5)
    else:
        for j in range(3):
            strip(
                mesh,
                m @ rot((j * 60, 0, j * 34)),
                r,
                u * 5,
                1.87 * pi,
                0,
                0,
                0.43 + j * 0.17,
                0.53 + j * 0.17,
                0.184 - j * 0.031,
                3 if j == 0 else 2,
            )
        panel((0, 0, 0), (0.71, 0.71, 0.71), 4, 3, (u * 90, 46, u * 90))
    for i in range(amount):
        a = tau * i / amount + u * 2
        strip(
            mesh,
            m,
            r,
            a,
            1.8,
            -0.5,
            1.68 + i % 3 * 0.26,
            1.06,
            0.89,
            0.023 if i % 2 else 0.015,
            3 if i % 3 else 5,
            22,
            0.35,
        )


def coil(mesh, e, p, speed, v, f, mask, lod):
    hit = e["hit"]
    t = clamp((f - e["f"]) / (hit - e["f"]))
    q = smooth(t / 0.88) * (1 - smooth((f - hit + 1) / 3))
    r = e.get("radius", 1) * q
    tilt = Vector((0.07, 0.12, 0)) * sin(7 * t)
    front = (v + tilt).normalized()
    m = aim(p[f], p[f] + front)
    for i in range(3 + lod):
        a = i * 2.4 + t * (6 + i * 0.43)
        strip(
            mesh,
            m @ rot((i * 44 + t * 80, i * 23, 0)),
            r,
            a,
            4.45,
            -0.52,
            0.44,
            0.43,
            0.72,
            0.028 + 0.02 * (i % 2),
            [3, 5, 4, 2, 3, 1, 5][i],
            24,
            0.4,
            mask,
        )
    for i in range(lod):
        points = []
        widths = []
        for j in range(14):
            u = j / 13
            a = i * 2.48 + t * 4 + u * pi
            k = sin(12.84 * int(f / 2) + j * 844.4 + i * 2827)
            size = (0.61 + 0.27 * k) * (1 - u * u) * r
            pt = m @ Vector((cos(a) * size, sin(a) * size, (1.48 - 2.03 * u + 0.18 * k) * r))
            points.append(pt)
            widths.append(0.021 * r * mask(pt) * sin(u * pi))
        mesh.tube(points, widths, 3 if i % 2 else 4)
    # Air intake lines spiral down toward the charging hand.
    for i in range(4 * lod):
        a = i * 2.4 + t * 3.2
        strip(
            mesh,
            m,
            r,
            a,
            -1.77 - i % 3 * 0.52,
            1.95 + 0.6 * sin(i * 17),
            -0.12,
            1.56 + 0.35 * sin(i * 3),
            0.28,
            0.009 + (i % 3) * 0.006,
            5 if i % 4 == 0 else 3,
            18,
            0.47,
            mask,
        )
    # Store swept intervals in world space so a fast turn cannot skip a frame.
    for k in range(lod + 1):
        a = tau * k / (lod + 1)
        rows = []
        for i in range(21):
            age = i / 20
            x = max(0, f - age * 4)
            j = int(x)
            mid = p[j].lerp(p[min(len(p) - 1, j + 1)], x - j)
            b = a + age * 0.87
            axis = m.to_3x3() @ Vector((cos(b), sin(b), 0))
            center = mid + axis * (0.27 * (1 - age * 0.52) * q)
            width = (
                (1 - age) ** 1.4 * mask(center) * clamp(max(speed[max(0, f - 3) : f + 1]) / 22) * 0.124 * q
            )
            rows.append(
                [
                    center + axis * width,
                    center + v * width * 0.47,
                    center - axis * width,
                    center - v * width * 0.47,
                ]
            )
        mesh.rows(rows, [4, 3, 2, 5 if k == 0 else 1], True)


def wind(mesh, e, origin, v, f, lod, mask):
    h = e["hit"]
    a = (f - h) / (e["end"] - h)
    z = distance(e, f)
    m = aim(origin, origin + v)
    r = e.get("radius", 1)
    t = clamp((f - h) / e["duration"])
    for j in range(2):
        q, size, offset = wave(e, j, f)
        power = sin(pi * q) ** 0.58
        mat = m @ tr((0, 0, -offset))
        for i in range(3 + lod):
            ang = 2 * pi * i / (3 + lod) + 2 * q + j
            strip(
                mesh,
                mat,
                1,
                ang,
                tau / (3 + lod) * 1.25,
                -0.15,
                0.14,
                size,
                size * 0.937,
                0.087 * r * power,
                5 if j == 0 else 3,
                16,
                0.17,
                mask,
            )
            strip(
                mesh,
                mat,
                1,
                ang + 0.72,
                tau / (3 + lod),
                -0.31,
                0.11,
                size * 0.91,
                size * 0.948,
                0.021 * r * power,
                4,
                16,
                0.1,
                mask,
            )
    power = clamp(0.12 + smooth(t / 0.26)) * (1 - smooth((a - 0.37) / 0.54)) * smooth((f - h + 1) / 2.8)
    for i in range(5 * lod):
        angle = i * 2.4 + a * 2
        s = (0.21 + (i % 6) * 0.052) * r
        dest = (0.78 + 0.47 * sin(2.45 * i + t * 4)) * r
        strip(
            mesh,
            m,
            1,
            angle,
            1.91 + sin(i),
            -0.06,
            -z + 0.41,
            s,
            dest,
            r * (0.015 + 0.019 * (i % 4)) * power,
            [2, 3, 5, 4, 1][i % 5],
            22,
            0.52,
            mask,
        )
    # A short contact star gives way to arcing blue discharges.
    flash = max(0, 1 - max(0, f - h) / 8) ** 1.7 if f >= h else 0
    for j in range(6 * lod):
        angle = j * 2.4
        direction = m.to_3x3() @ Vector((cos(angle), sin(angle), 0.18 * cos(3 * j)))
        mid = origin + direction * (0.69 + 1.78 * (1 - flash)) * r + v * (1 - flash) * r
        distal = mid + direction * flash * r * (0.65 + 0.96 * abs(sin(92 * j)))
        w = flash * r * mask(mid) * mask(distal.lerp(mid, 0.3)) * (0.061 + 0.05 * (j % 2))
        mesh.tube([mid - direction * flash * r * 0.68, mid, distal], [0, w, 0], 4 if j % 3 else 5)
    for j in range(lod + 1):
        chain = []
        radii = []
        for k in range(17):
            u = k / 16
            alpha = j * 2.4 + t * 5 + u * 2.43
            rough = sin(k * 133 + j * 294 + int(f / 2) * 39.1)
            size = (0.84 + 0.4 * rough) * r * max(0, sin(u * pi)) ** 0.52
            point = m @ Vector((cos(alpha) * size, sin(alpha) * size, -z * u + 0.27 * rough))
            chain.append(point)
            radii.append(power * mask(point) * (0.012 + 0.005 * rough) * max(0, sin(pi * u)))
        mesh.tube(chain, radii, 4 if j % 2 else 3)
    # Detached impact shards spread in a biased cone. No shards lead the release.
    for j in range(24 * lod):
        q = clamp((a - (j % 7) * 0.013) / (0.41 + 0.47 * (j % 9) / 9))
        rad = (0.5 + ((j * 7) % 17) / 4.2) * r
        angle = j * 2.399
        delta = Vector((rad * cos(angle), rad * sin(angle), -(0.28 + 0.85 * sin(j * 135.24)) * r * 3))
        center = (
            origin + (m.to_3x3() @ delta) * (1 - (1 - q) ** 2) + v * z * (0.14 + 0.55 * ((j * 7) % 9) / 9)
        )
        center.y -= q * q * 1.6
        axis = (center - origin).normalized()
        mag = max(0, sin(q * pi)) ** 0.69 * (0.28 + 0.53 * (j % 5) / 5) * r * mask(center) if a >= 0 else 0
        mesh.tube(
            [center - axis * mag, center, center + axis * mag * 0.22], [0, 0.036 * mag, 0], [3, 5, 4][j % 3]
        )


def plates(mesh, e, origin, v, f, lod):
    r = e.get("radius", 1)
    front, side = axes(v)
    length = e.get("travel", 6) / 11
    for sign in (-1, 1):
        for i in range(12):
            m, u = ground(e, origin, v, f, i, sign)
            w = u**0.28
            meshbox(
                mesh,
                m,
                (0, 0, 0),
                (0.79 * r * w, 0.28 * r * w, 0.89 * length * w),
                7,
                5 if i % 3 == 1 else 2,
            )
            meshbox(
                mesh, m, (0, 0.146 * r * w, 0), (0.45 * r * w, 0.015 * r * w, 0.078 * w), 3 if i % 3 else 5
            )
            for k in range(lod):
                j = sign * (i * 7 + 3 * k)
                angle = sin(j * 3.66)
                p = m.translation + side * sign * (0.28 + u * 0.81) * (1 + angle * 0.41) * r
                p.y = e["floor"] + r * (u * (0.25 + 0.7 * abs(angle)) - 0.08)
                w2 = (0.16 + 0.11 * sin(j)) * u * r
                meshbox(
                    mesh,
                    tr(p) @ rot((230 * u + 90 * j, 70 * j, 170 * u)),
                    (0, 0, 0),
                    (w2, 0.57 * w2, 1.6 * w2),
                    7,
                    2 if k == 0 else 7,
                )
                q = p + side * sign * (k + 1) * 0.18
                q.y = e["floor"] + 0.034
                mesh.tube(
                    [q - front * length, q, q + front * length], [0, 0.037 * r * u, 0], 5 if k == 1 else 3
                )


def sampler(d, t, samples):
    e = t["strikes"][d["source"]]
    p, speed, v = path(t, e, samples)
    origin = p[e["hit"]]
    part, offset = reference(t["rig"])["sockets"]["Gaze"]
    lod = min(t["detail"].get("vfx", 3), {"mobile": 1, "balanced": 2}.get(t["optimize"], 4))

    def draw(mesh, f, gain):
        face = samples[f]["actors"][e["actor"]]["body"][part] @ Vector(offset)
        mask = eye_guard(samples[f], face, 0.67)
        if d["kind"] == "coil":
            coil(mesh, e, p, speed, v, f, mask, lod)
        elif d["kind"] == "gauntlet":
            m, g, u = flight(e, origin, v, f)
            glove(
                mesh, m, g, u, e["form"], lod * 2, -1 if e.get("socket", "Right").startswith("Left") else 1
            )
        elif d["kind"] == "slipstream":
            wind(mesh, e, origin, v, f, lod, mask)
        else:
            plates(mesh, e, origin, v, f, lod)

    return draw
