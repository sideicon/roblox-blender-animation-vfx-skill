"""Small synthetic poses for v0.4 exchanges, impact geometry, audio and replay."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bpy  # noqa: F401
import board
import contact
import effects
import energy_sound
import impact
import layers
import motion
import numpy as np
import replay
from mathutils import Vector


def scene(rig="R15", kind="evade"):
    return dict(
        name="Sample",
        rig=rig,
        size=[640, 288],
        detail=dict(animation=4, vfx=4, sfx=4),
        optimize="auto",
        fps=24,
        frames=35,
        actors=[
            dict(id=n, keys=[dict(f=0, p=[x, 2.66, 0]), dict(f=34, p=[x * 0.5, 2.66, 0])])
            for n, x in [("A", -3), ("B", 3)]
        ],
        exchanges=[dict(id="Step", f=14, actor="A", target="B", kind=kind, reaction="duck", camera=1)],
        camera=[
            dict(f=0, eye=[0, 3, -10], at=[0, 2, 0], fov=45),
            dict(f=17, eye=[5, 6, -10], at=[0, 2, 0], fov=40, cut=True),
        ],
    )


def pose(t):
    return motion.sample(t, t["rig"])[2]


class Direction(unittest.TestCase):
    def test_cut_through_hold(self):
        t = scene()
        t["exchanges"][0].update(end=21)
        p, _, s = motion.sample(t, "R15")
        meta = replay.collect(t, p, s, [], contact.report(t, p, s))
        events = s[0]["direction"]
        events["events"][0]["onScreen"].remove(19)
        rows = board.select(meta, events, True)
        self.assertEqual([r["f"] for r in rows], [15, 19])
        self.assertIn(["Step", 19, "off screen"], rows[1]["review"])
        self.assertFalse(rows[0]["review"])
        with self.assertRaisesRegex(ValueError, "exchanges"):
            board.select(meta, None, True)

    def test_r6_gaze_r15_waist(self):
        for rig in ("R6", "R15"):
            t = scene(rig)
            original = pose(dict(t, exchanges=[]))
            s = pose(t)
            evt = s[0]["direction"]["events"][0]
            self.assertEqual(evt["onScreen"], [14])
            self.assertGreater(evt["maxGazeDegrees"], 0)
            self.assertEqual(evt["maxTorsoDegrees"] > 0, rig == "R15")
            self.assertGreater(evt["speed"], 1)
            self.assertLess(s[13]["fov"], original[13]["fov"])
            self.assertEqual(s[17]["cam"], original[17]["cam"])
            self.assertEqual(s[17]["fov"], original[17]["fov"])
            self.assertEqual(s[0]["direction"]["shots"][1]["f"], 17)
            foot = "RightFoot" if rig == "R15" else "Right Leg"
            for a, b in zip(s, original):
                self.assertEqual(a["actors"]["B"]["body"][foot], b["actors"]["B"]["body"][foot])
            self.assertEqual(s[0]["direction"], pose(t)[0]["direction"])

    def test_body_lock_and_false_dodge(self):
        t = scene(kind="body")
        # A proxy at head height touches B throughout the requested range.
        t["actors"][0]["extras"] = [
            dict(part="Head", p=[4.8, 0, 0], size=[0.4, 0.3, 0.2], role="weapon", name="Rod")
        ]
        t["exchanges"][0].update(end=16, reaction="brace")
        p, _, s = motion.sample(t, "R15")
        base = pose(dict(t, exchanges=[]))
        self.assertEqual(contact.measure(t, p, s), contact.measure(t, p, base))
        r = s[0]["direction"]["events"][0]
        hits = {h["f"]: h["point"] for h in contact.measure(t, p, s)}
        self.assertEqual(r["path"], [hits[i] for i in range(14, 17)])
        t["exchanges"][0]["kind"] = "evade"
        with self.assertRaisesRegex(ValueError, "evasion made contact"):
            pose(t)
        t["exchanges"][0]["kind"] = "shield"
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            pose(t)

    def test_debris_timing_and_cost(self):
        t = scene(kind="ground")
        t["exchanges"][0].update(point=[0, 0, 0], material="stone")
        t["breakables"] = [dict(event="Step", p=[3, 0.5, 0], size=[2, 1, 1], waveSpeed=12, split=[2, 1, 1])]
        s = pose(t)
        full = effects.build(t, t["rig"], s)
        compact = effects.build(dict(t, optimize="mobile"), t["rig"], s)
        self.assertLess(len(compact), len(full))
        walls = [d for d in compact if d.get("scenery")]
        self.assertEqual(len(walls), 2)
        changes = []
        for d in walls:
            changes.append(next(i for i, k in enumerate(d["keys"]) if k != d["keys"][0]))
        self.assertLess(changes[0], changes[1])
        self.assertGreater(changes[0], 14)
        self.assertEqual(effects.build(dict(t, blocking=True), t["rig"], s), [])
        for i in range(100):
            p, _ = impact.flight(Vector((1, 2, 0)), Vector((1, -4, 0)), i / 24, 0.1, 30)
            self.assertGreaterEqual(p.y, 0.0999)
        t["breakables"][0]["split"] = [10, 10, 1]
        with self.assertRaisesRegex(ValueError, "72"):
            impact.tracks(t, s)

    def test_topology_and_fallbacks(self):
        for rig in ("R6", "R15"):
            t = scene(rig, "ground")
            t["layers"] = [
                dict(
                    kind="dial",
                    actor="B",
                    part="LeftHand",
                    world=True,
                    offset=[0, 0, 0],
                    id="D",
                    f=14,
                    end=26,
                    radius=1,
                ),
                *[
                    dict(kind=k, id=k, f=14, end=26, event="Step", radius=2)
                    for k in ("pressure", "rupture")
                ],
            ]
            s = pose(t)
            self.assertTrue(any(d.get("follow") for d in impact.tracks(t, s)))
            for d in t["layers"]:
                draw = impact.mesh_pass(d, t, s, 14)
                geometry = []
                for f, gain in [(14, 0), (18, 1), (26, 0)]:
                    sample = layers.Drawing()
                    draw(sample, f, gain)
                    self.assertTrue(sample.faces)
                    self.assertTrue(np.isfinite(np.array(sample.points)).all())
                    geometry.append((len(sample.points), sample.faces, sample.slots))
                self.assertEqual(geometry[0], geometry[1])
                self.assertEqual(geometry[1], geometry[2])

    def test_material_cues(self):
        waves = []
        for key in impact.PALETTES:
            t = scene(kind="pulse")
            t["exchanges"][0]["material"] = key
            impact.score(t, pose(t))
            c = t["sfx"]
            self.assertEqual([v["f"] for v in c], [14, 14, 16, 17])
            self.assertEqual(c[0]["kind"], "contact_" + key)
            y = energy_sound.energy(c[0]["kind"], np.random.default_rng(12), 24000, 1.0, 48000)
            self.assertTrue(np.isfinite(y).all())
            self.assertGreater(np.abs(y).max(), 0.0)
            self.assertFalse(any(np.array_equal(y, z) for z in waves))
            waves.append(y)
        t = scene()
        impact.score(t, pose(t))
        self.assertEqual([c["kind"] for c in t["sfx"]], ["pass"])

    def test_validation(self):
        for extra in [
            dict(id=".."),
            dict(f=-1),
            dict(end=36),
            dict(tail=0),
            dict(camera=5),
            dict(target="A"),
            dict(kind="unknown"),
            dict(side=0),
            dict(shards=9.7),
            dict(material="ink"),
        ]:
            t = scene()
            t["exchanges"][0].update(extra)
            with self.assertRaises(ValueError):
                pose(t)
        t = scene()
        t["exchanges"].append(dict(t["exchanges"][0]))
        with self.assertRaisesRegex(ValueError, "unique"):
            pose(t)

    def test_replay(self):
        t = scene()
        t["name"] = "Unit </script>"
        p, _, s = motion.sample(t, t["rig"])
        meta = replay.collect(t, p, s, [], contact.report(t, p, s))
        self.assertEqual(meta["exchanges"][0]["id"], "Step")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "replay.json").write_text(json.dumps(meta))
            before = root / "before & after.mp4"
            master = root / "film.mp4"
            before.write_bytes(b"one")
            master.write_bytes(b"two")
            replay.write(root, before=before)
            page = (root / "film.html").read_text(encoding="utf8")
            self.assertIn("before%20%26%20after.mp4", page)
            self.assertNotIn("Unit </script>", page)
            replay.write(root, before=before, embed=True, destination=root / "embed.html")
            self.assertEqual(
                (root / "embed.html").read_text(encoding="utf8").count("data:video/mp4;base64,"), 2
            )
            with self.assertRaisesRegex(ValueError, "different"):
                replay.write(root, before=master, destination=root / "bad.html")


if __name__ == "__main__":
    unittest.main()
