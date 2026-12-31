"""Exercise the performance pass using the neutral template and short synthetic motion."""

import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bpy  # noqa: F401
import detail
import effects
import motion
import performance
import resonance
import studio
import layers
from mathutils import Vector
import numpy as np
from energy_sound import energy


def source():
    t = json.loads((ROOT / "assets/template.json").read_text())
    t.update(frames=38, detail=4, compactStudio=True)
    a = t["actors"][0]
    a["keys"].append(dict(f=18, p=[0.35, 2.75, 0.1], pose={"UpperTorso": [0, 25, 0]}))
    a["expression"] = dict(
        target=[4, 3, -11], keys=[dict(f=0, blink=0), dict(f=7, blink=1), dict(f=10, blink=0, light=1)]
    )
    a["streamers"] = [
        dict(
            part="UpperTorso",
            offset=[0.4, 0.6, 0.7],
            length=2.2,
            links=6,
            keys=[dict(f=12, z=75), dict(f=15, z=8)],
        )
    ]
    t["fx"] = [
        dict(
            kind="beam",
            actor="Lead",
            f=1,
            fire=10,
            hit=18,
            boost=20,
            stop=27,
            end=33,
            to=[0.5, 3, -14],
            resonance=dict(water=0, shore=1.5),
        )
    ]
    return t


def compile_take(t, tier=4):
    return detail.compile_take(
        t,
        SimpleNamespace(
            tier=tier, animation_tier=None, sfx_tier=None, vfx_tier=None, secondary=None, optimize=None
        ),
    )


def sample(t):
    p, _, s = motion.sample(t, t["rig"])
    bank = effects.build(t, t["rig"], s)
    return p, s, bank


class Resonance(unittest.TestCase):
    def test_face_and_cloth(self):
        for rig in ("R15", "R6"):
            t = compile_take(dict(source(), rig=rig))
            _, s, tracks = sample(t)
            a = t["actors"][0]
            side, pts = performance.simulate(t, a, a["streamers"][0], s)
            for f, chain in enumerate(pts):
                pin = s[f]["actors"]["Lead"]["body"][side] @ Vector((0.4, 0.6, 0.7))
                self.assertLess((chain[0] - pin).length, 1e-5)
                self.assertAlmostEqual(sum((p - q).length for p, q in zip(chain, chain[1:])), 2.2, 5)
            self.assertGreater((pts[15][-1] - pts[0][-1]).length, 0.1)
            eye = next(d for d in tracks if d["name"].endswith(".RIris"))
            self.assertEqual(eye["follow"], "Head")
            self.assertTrue(eye["scenery"])
            self.assertLess(eye["keys"][7][1][1], 0.003)
            self.assertLess(eye["keys"][7][0][2] * -1, 0.57)
            self.assertGreater(eye["keys"][10][1][1], 0.1)
            self.assertEqual(performance.channel(a["expression"]["keys"], "blink", 7), 1)
            report = performance.report(t, s, tracks)
            self.assertLess(report["audit"]["Lead.streamer1"]["maxGap"], 0.0001)
            self.assertLess(report["audit"]["01.beam.core"]["targetDrift"], 0.0001)

    def test_material_phases(self):
        t = compile_take(source())
        e = t["fx"][0]
        _, samples, tracks = sample(t)
        bank = {d["name"]: d for d in tracks}
        core = bank["01.beam.core"]
        path = resonance.path(e, core, 20)
        times = path[-1]
        self.assertAlmostEqual(times[-1], 18, 3)
        self.assertTrue(all(a < b for a, b in zip(times, times[1:])))
        self.assertEqual(resonance.surface(e, path, 10, 10, 24, 1)[2], 0)
        self.assertGreater(resonance.surface(e, path, 22, 10, 24, 1)[2], 0)
        self.assertTrue(any(q.get("studioProxy") for q in tracks))
        for d in t["layers"]:
            if d["kind"] not in resonance.PALETTES:
                continue
            draw = resonance.sampler(d, t, bank, samples)
            sets = []
            for f in (d["f"], (d["f"] + d["end"]) // 2, d["end"]):
                m = layers.Drawing()
                draw(m, f, 1)
                self.assertTrue(m.faces)
                self.assertTrue(np.isfinite(np.array(m.points)).all())
                sets.append((len(m.points), m.faces, m.slots))
            self.assertEqual(sets[0], sets[1])
            self.assertEqual(sets[0], sets[2])

    def test_no_layers_and_budgets(self):
        highest = []
        for tier in (1, 2, 3, 4):
            t = compile_take(source(), tier)
            _, _, tracks = sample(t)
            highest.append(len([x for x in t["sfx"] if x["name"].startswith("Field")]))
            self.assertTrue(any(x["name"] == "01.beam.core" for x in tracks))
            self.assertTrue(any(x["name"].endswith(".LIris") for x in tracks))
        self.assertTrue(all(x < y for x, y in zip(highest, highest[1:])))
        t = compile_take(source())
        t.pop("layers")
        tracks = sample(t)[2]
        self.assertFalse(any(x.get("studioProxy") for x in tracks))
        self.assertTrue(any("Foam" in x["name"] for x in tracks))

    def test_mobile_keeps_motion_and_two_wakes(self):
        t = compile_take(dict(source(), optimize="auto"))
        _, _, tracks = sample(t)
        mobile = {d["name"]: d for d in tracks if d["quality"] == 1}
        self.assertIn("01.beam.core", mobile)
        self.assertIn("01.beam.shock0.0", mobile)
        self.assertIn("01.beam.shock1.0", mobile)
        self.assertNotIn("01.beam.muzzle.0", mobile)
        self.assertNotIn("01.beam.crown0", mobile)
        self.assertEqual(sum("Cloth0_Lead" in key for key in mobile), 6)
        wakes = [q for name, q in mobile.items() if "Foam" in name]
        self.assertEqual(len(wakes), 6)
        for q in wakes:
            self.assertTrue(q["scenery"])
            self.assertGreater(max(key[1][2] for key in q["keys"]), 0.1)
        low = compile_take(dict(source(), optimize="mobile"))
        _, frames, reduced = sample(low)
        self.assertEqual(set(q["name"] for q in reduced), set(mobile))
        performance.report(low, frames, reduced)

    def test_lossless_keys(self):
        t = compile_take(source())
        tracks = sample(t)[2]
        packed = studio.pack_tracks(tracks)
        self.assertEqual(studio.unpack_tracks(packed), tracks)
        self.assertLess(len(json.dumps(packed)), len(json.dumps(tracks)))
        with self.assertRaisesRegex(ValueError, "reference"):
            studio.unpack_tracks([dict(keys=[1])])

    def test_studio_stage_subset(self):
        t = compile_take(source())
        t["stage"] = [dict(name="Distant mist", filmOnly=True), dict(name="Pier")]
        parts, origins, frames = motion.sample(t, t["rig"])
        t["actors"][0].setdefault("extras", [])
        info = {}
        data = json.loads(studio.runtime_data(t, parts, origins, frames, [], info))
        self.assertEqual(data["stage"], [dict(name="Pier")])
        self.assertEqual((info["filmStageEntries"], info["studioStageEntries"]), (2, 1))
        self.assertEqual(len(t["stage"]), 2)

    def test_validation(self):
        for val in [{"blink": 2}, {"track": -0.7}, {"y": 2}, {"eye": 1}, {"f": 3.4}]:
            t = compile_take(source())
            t["actors"][0]["expression"]["keys"] = [dict({"f": 0}, **val)]
            with self.assertRaises(ValueError):
                sample(t)
        t = source()
        t["fx"][0]["resonance"]["shore"] = 100
        with self.assertRaisesRegex(ValueError, "Shore"):
            sample(compile_take(t))
        t = source()
        t["actors"][0]["streamers"][0]["links"] = 0
        with self.assertRaisesRegex(ValueError, "cloth"):
            sample(compile_take(t))

    def test_sfx_and_legacy(self):
        for name in ("induction", "whitewater", "pressure", "pinch", "flyby"):
            y = energy(name, np.random.default_rng(17), 22000, 1.0, 48000)
            self.assertTrue(np.isfinite(y).all())
            self.assertEqual(y.shape, (22000, 2))
            self.assertGreater(abs(y).max(), 0.05)
            self.assertTrue(np.array_equal(y, energy(name, np.random.default_rng(17), 22000, 1.0, 48000)))
        t = source()
        del t["actors"][0]["streamers"], t["actors"][0]["expression"], t["fx"][0]["resonance"]
        base = compile_take(t)
        self.assertFalse(any(q["kind"] in resonance.PALETTES for q in base["layers"]))
        self.assertFalse(any(q["name"].startswith("RX.") for q in sample(base)[2]))


if __name__ == "__main__":
    unittest.main()
