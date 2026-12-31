"""Synthetic orbit, timing, projection, equipment and publication regressions."""

import base64
from copy import deepcopy
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bpy  # noqa: F401
from mathutils import Vector
import board, detail, effects, layers, motion, orbit, performance, replay, volley


def make(rig="R15", tier=4):
    t = json.loads((ROOT / "assets/template.json").read_text())
    t.update(
        rig=rig,
        frames=48,
        detail=tier,
        optimize="auto",
        stage=[dict(name="Ground", p=[0, -0.26, -4], size=[23, 0.5, 25], color="445170")],
        replay=dict(orbitTargets=[dict(name="East gate", at=[0, 3, -8])]),
        volleys=[
            dict(
                id="Echo", f=2, release=8, hit=17, count=5, interval=3, to=[0, 3, -8], finish=35, kick=0.54
            )
        ],
    )
    return t


def load(t):
    a = SimpleNamespace(
        tier=None, animation_tier=None, vfx_tier=None, sfx_tier=None, secondary=None, optimize=None
    )
    take = detail.compile_take(t, a)
    parts, _, s = motion.sample(take, take["rig"])
    tracks = effects.build(take, take["rig"], s)
    return take, parts, s, tracks


class Orbit(unittest.TestCase):
    def test_orbit_geometry(self):
        for rig in ("R6", "R15"):
            source = make(rig)
            t, parts, s, bank = load(source)
            prior = deepcopy(t)
            data = orbit.pack(t, parts, s, bank)
            self.assertEqual(t, prior)
            self.assertEqual(data["cast"], ["Lead"])
            self.assertEqual(data["count"], 48)
            self.assertEqual(data["targets"][0][0], "East gate")
            self.assertFalse(data["limited"])
            payload = base64.b64decode(data["buffer"], validate=True)
            for group, v in data["frames"].items():
                self.assertEqual(len(v), 48)
                for item in v:
                    if item:
                        self.assertLessEqual(sum(item) * 64, len(payload))
            self.assertEqual(data["frames"]["stage-box"][0], data["frames"]["stage-box"][-1])
            for f in (0, 13, 24, 44):
                start, _ = data["frames"]["body-box"][f]
                for i, part in enumerate(parts):
                    mat = struct.unpack_from("<16f", payload, (start + i) * 64)
                    pt = s[f]["actors"]["Lead"]["body"][part["name"]].translation
                    self.assertLess((Vector([mat[3], mat[7], mat[11]]) - pt).length, 1e-5)
            self.assertIsNone(orbit.pack(t, parts, s, bank, limit=1))
            small = orbit.pack(t, parts, s, bank, limit=(48 * len(parts) + 5) * 64)
            self.assertTrue(small["limited"])
            self.assertLessEqual(len(base64.b64decode(small["buffer"])), (48 * len(parts) + 5) * 64)

    def test_live_transform(self):
        t, parts, s, _ = load(make())
        cf = motion.cf(motion.tr([0, 0.2, -1]))
        track = dict(
            name="Test.Follow",
            start=1,
            shape="gem",
            color="FF1100",
            owner="Lead",
            follow="RightHand",
            keys=[[cf, [1, 1, 1]]],
        )
        data = orbit.pack(t, parts, s, [track])
        row = data["frames"]["fx-gem"]
        self.assertIsNone(row[0])
        self.assertIsNone(row[2])
        m = struct.unpack_from("<16f", base64.b64decode(data["buffer"]), row[1][0] * 64)
        hit = s[1]["actors"]["Lead"]["body"]["RightHand"] @ Vector((0, 0.2, -1))
        self.assertLess((hit - Vector([m[3], m[7], m[11]])).length, 1e-5)

    def test_three_modes(self):
        for rig in ("R15", "R6"):
            for shape in ["blade", "shard", "orb"]:
                raw = make(rig)
                e = raw["volleys"][0]
                e.pop("to")
                e.update(target="Mover", shape=shape, targetPart="Head", targetOffset=[0.4, 0.2, 0])
                target = deepcopy(raw["actors"][0])
                target.update(
                    id="Mover",
                    keys=[dict(f=0, p=[1, 2.8, -8], pose={}), dict(f=47, p=[-2, 3, -11], pose={})],
                )
                target.pop("feet", None)
                target.pop("r6stance", None)
                raw["actors"].append(target)
                t, parts, s, bank = load(raw)
                hits = performance.report(t, s, bank)["audit"]["Echo"]["impacts"]
                self.assertEqual([q["frame"] for q in hits], [17, 20, 23, 26, 29])
                for i, q in enumerate(hits):
                    self.assertLess(q["tipError"], 0.0001)
                    f = q["frame"]
                    tip = volley.tip(next(d for d in bank if d["name"] == f"RX.Echo.Tip{i}"), f)
                    dest = s[f]["actors"]["Mover"]["body"]["Head"] @ Vector((0.4, 0.2, 0))
                    self.assertLess((tip - dest).length, 0.0001)

    def test_cues_and_tiers(self):
        for tier in range(1, 5):
            raw = make(tier=tier)
            raw["optimize"] = "mobile" if tier == 1 else "full"
            t, parts, s, bank = load(raw)
            volley.score(t, s)
            self.assertEqual(len([d for d in bank if d.get("orbitTip")]), 5)
            self.assertEqual(len([d for d in bank if d.get("spill") == 90]), 5)
            self.assertEqual([a["f"] for a in t["sfx"] if "_Strike" in a["name"]], [17, 20, 23, 26, 29])
            m = replay.collect(t, parts, s, bank, {"hits": []})
            self.assertEqual([x["f"] for x in board.select(m, impacts=True)], [17, 20, 23, 26, 29, 35])
            if tier > 1:
                route = next(a["panKeys"] for a in t["sfx"] if a["name"] == "Echo_Flight1")
                self.assertEqual([route[0][0], route[-1][0]], [11, 20])
            if tier >= 3:
                d = next(d for d in t["layers"] if d["kind"] == "salvo")
                draw = layers.sampler(d, t, {q["name"]: q for q in bank}, s)
                initial = draw(d["f"])
                for k in range(d["f"], d["end"] + 1):
                    sample = draw(k)
                    self.assertEqual(initial.faces, sample.faces)
                    self.assertEqual(initial.slots, sample.slots)
                    self.assertEqual(len(initial.points), len(sample.points))

    def test_blockers(self):
        t = make()
        t["stage"].append(dict(name="Pillar", size=[2, 5, 1], p=[0, 3, 0], r=[0, 30, 0]))
        f = dict(cam=motion.aim([0, 3, 5], [0, 3, -5]))
        point = Vector((0, 3, -5))
        cases = replay.sightlines(t, [f] * 3, [(4, point)] * 3, [[4, [640, 360]], [4, None], [4, [2, 2]]])
        self.assertEqual(cases[0]["review"], ["behind Pillar"])
        self.assertEqual(cases[1]["review"], ["off screen"])
        self.assertIn("near edge", cases[2]["review"])

    def test_cut_and_equipment(self):
        t = make()
        t["camera"].append(dict(t["camera"][0], f=18, cut=True))
        a, _, s, _ = load(t)
        t["volleys"][0]["kick"] = 0
        _, _, still, _ = load(t)
        self.assertNotEqual(s[17]["cam"], still[17]["cam"])
        self.assertEqual(s[18]["cam"], still[18]["cam"])
        e = dict(name="Guard", part="RightHand", p=[0, 0, -1], size=[1, 1, 1], color="ABCDEF")
        a["actors"][0]["extras"] = [
            dict(e, role="weapon"),
            dict(e, role="shield"),
            dict(e, role="weapon", moveProp=False),
            dict(e, role="outfit"),
        ]
        motion.decor(a, "R6")
        expected = [True, True, False, None]
        self.assertEqual([x.get("moveProp") for x in a["actors"][0]["extras"]], expected)
        self.assertEqual(a["actors"][0]["extras"][0]["part"], "Right Arm")

    def test_portable_player(self):
        t = make()
        bad = "</script><svg onload=alert(1)>"
        t["replay"]["orbitTargets"][0]["name"] = bad
        t, p, s, b = load(t)
        with tempfile.TemporaryDirectory() as root:
            project = Path(root)
            movie = project / "film.mp4"
            movie.write_bytes(b"placeholder")
            replay.analyze(project, t, p, s, b)
            replay.write(project, embed=True)
            page = (project / "film.html").read_text("utf8")
            self.assertNotIn(bad, page)
            self.assertEqual(page.count("</script>"), 1)
            self.assertIn("getContext('webgl2'", page)
            for control in ("sideView", "topView", "fx", "trails", "stageSwitch"):
                self.assertIn(f'id="{control}"', page)
                self.assertIn(f"by('{control}')", page)
            replay.write(project, destination=project / "small.html", orbit=False)
            self.assertNotIn('"buffer":', (project / "small.html").read_text("utf8"))
            self.assertIsNone(orbit.bake(project, dict(t, replay=dict(orbit=False)), p, s, b))
            cache = json.loads((project / "orbit.json").read_text())
            cache["count"] -= 1
            (project / "orbit.json").write_text(json.dumps(cache))
            with self.assertRaises(ValueError):
                replay.write(project, destination=project / "bad.html")

    def test_invalid(self):
        for bad in [
            dict(count=0),
            dict(count=33),
            dict(interval=0),
            dict(finish=30),
            dict(to=[0, 1]),
            dict(typo=True),
            dict(target="Lead"),
            dict(colors=["bad"]),
            dict(part="Missing"),
            dict(kick=5),
        ]:
            t = make()
            t["volleys"][0].update(bad)
            with self.assertRaises(ValueError):
                load(t)
        self.assertFalse(orbit.active(dict(replay=dict(orbit=False))))
        with self.assertRaises(ValueError):
            orbit.active(dict(replay=dict(orbit="false")))


if __name__ == "__main__":
    unittest.main()
