"""Synthetic, unpublished test poses for the v0.3 R15 solver and mask diagnostics."""

import itertools
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import bpy  # noqa: F401
import effects
import motion
import numpy as np
import polish
import shadow
from mathutils import Vector


def take():
    a = {"id": "A", "keys": [{"f": 0, "p": [0, 2.66, 0]}, {"f": 10, "p": [0, 2.66, 0]}]}
    return {
        "actors": [a],
        "fps": 24,
        "frames": 11,
        "rig": "R15",
        "camera": [{"f": 0, "eye": [0, 3, -10], "at": [0, 2, 0], "fov": 40}],
        "detail": {"animation": 4, "vfx": 4},
        "optimize": "full",
    }


def planted(t):
    cfg = {
        "plants": {
            "Left": [
                {"f": 0, "end": 2, "at": [-0.5, 0.35, 0], "yaw": 178},
                {"f": 8, "end": 10, "at": [-0.5, 0.35, -0.6], "lift": 0.24, "yaw": -178},
            ],
            "Right": [{"f": 0, "end": 10, "at": [0.5, 0.35, 0.12]}],
        },
        "transfer": 0.2,
        "loads": [{"f": 0, "peak": 5, "end": 10, "offset": [0, -0.07, 0]}],
    }
    t["actors"][0]["polish"] = cfg
    return cfg


class Motion(unittest.TestCase):
    def test_legacy_and_r6(self):
        t = take()
        for kind in ("R6", "R15"):
            _, _, samples = motion.sample(t, kind)
            self.assertNotIn("polish", samples[0]["actors"]["A"])
        planted(t)
        with self.assertRaisesRegex(ValueError, "R15"):
            motion.sample(t, "R6")

    def test_phase_pivot_and_transfer(self):
        t = take()
        cfg = planted(t)
        cfg["heels"] = [{"f": 0, "peak": 5, "end": 10, "side": "Right", "degrees": 18}]
        p, _, s = motion.sample(t, "R15")
        m = s[5]["actors"]["A"]
        self.assertAlmostEqual(m["root"].translation.y, 2.59, 5)
        self.assertAlmostEqual(m["root"].translation.x, 0.1, 5)
        left = m["polish"]["feet"]["Left"]
        self.assertAlmostEqual(left[0].y, 0.59, 5)
        self.assertAlmostEqual(left[1], 180)
        self.assertFalse(left[2])
        right = m["body"]["RightFoot"]
        self.assertLess((right @ Vector((0, -0.175, -0.6)) - Vector((0.5, 0, -0.6))).length, 0.0001)
        self.assertGreater((right @ Vector((0, -0.175, 0.6))).y, 0.3)
        report = polish.audit(t, p, s)["actors"]["A"]
        self.assertLess(report["worst"]["plantError"], 1e-4)
        self.assertEqual(report["frames"][5]["support"], ["Right"])

    def test_reach_and_pin(self):
        t = take()
        cfg = planted(t)
        t["actors"][0]["keys"][0]["p"][1] = 3.08
        _, _, s = motion.sample(t, "R15")
        self.assertGreater(s[0]["actors"]["A"]["polish"]["drop"], 0.08)
        cfg["pins"] = [0]
        with self.assertRaisesRegex(ValueError, "root drop"):
            motion.sample(t, "R15")
        cfg["plants"]["Left"][1]["f"] = 2
        with self.assertRaisesRegex(ValueError, "windows"):
            motion.sample(t, "R15")

    def test_shin_floor_and_rate(self):
        t = take()
        cfg = planted(t)
        cfg.update(shinFloor=0.002, rollRate=120)
        cfg["plants"]["Right"][0]["at"] = [0.5, 0.35, 0.65]
        cfg["loads"][0]["offset"] = [0, -0.25, 0]
        p, _, s = motion.sample(t, "R15")
        r = polish.audit(t, p, s)["actors"]["A"]
        rolls = [row["RightHeelDegrees"] for row in r["frames"]]
        self.assertGreater(max(rolls), 0)
        self.assertLessEqual(max(abs(a - b) for a, b in itertools.pairwise(rolls)), 5.001)
        for frame in s:
            m = frame["actors"]["A"]["body"]["RightLowerLeg"]
            clearance = m.translation.y - sum(abs(m[1][i]) * v for i, v in enumerate([0.46, 0.38, 0.465]))
            self.assertGreaterEqual(clearance, 0.00199)

    def test_staff_and_free_arm_guard(self):
        t = take()
        actor = t["actors"][0]
        actor["keys"][0]["staff"] = [[0.8, -0.9, -0.64], [-0.9, -0.4, -1.1]]
        actor["keys"][1]["staff"] = [[0.42, -0.37, -0.91], [-1.12, -0.29, -1.43]]
        actor["polish"] = {"staffSpan": 1.61}
        parts, _, s = motion.sample(t, "R15")
        self.assertLess(polish.audit(t, parts, s)["actors"]["A"]["worst"]["gripError"], 0.0001)
        actor["corrections"] = {"rig": "R15", "frames": {"3": {"LeftHand": [1, 2, 3]}}}
        with self.assertRaisesRegex(ValueError, "free arm"):
            motion.sample(t, "R15")
        with self.assertRaisesRegex(ValueError, "Infeasible"):
            polish.staff(Vector((0, 0, 0)), Vector((1, 0, 0)), 2, 0.1)
        with self.assertRaisesRegex(ValueError, "correction"):
            polish.staff(Vector((1, 0, -3)), Vector((-1, 0, -3)), 1.6, 0)

    def test_landing_release(self):
        t = take()
        planted(t)
        t["fx"] = [
            {
                "f": 8,
                "end": 10,
                "kind": "footfall",
                "part": "LeftFoot",
                "offset": [0, -0.175, 0],
                "count": 6,
            }
        ]
        _, _, samples = motion.sample(t, "R15")
        fx = effects.build(t, "R15", samples)
        self.assertTrue(fx)
        for track in fx:
            self.assertAlmostEqual(track["release"]["origin"][1], 0, 5)
            self.assertEqual(track["release"]["frame"], 8)
            self.assertNotIn("follow", track)


class Maps(unittest.TestCase):
    def test_signed_changes_and_occlusion(self):
        z = np.zeros((160, 220), dtype=bool)
        a = z.copy()
        a[40:60, 50:70] = True
        b = ~z
        state = shadow.MotionMap(z.shape, 12)
        self.assertIsNone(state.update(a, z, b)["motionAgreement"])
        self.assertEqual(state.update(z, a, b)["motionAgreement"], 0.0)
        self.assertEqual(state.update(a, z, ~a)["motionMismatchPx"], 0)
        reset = shadow.MotionMap(z.shape, 18)
        self.assertIsNone(reset.update(a, a, b)["motionAgreement"])
        self.assertEqual(reset.update(z, z, b)["motionAgreement"], 1.0)
        self.assertIsNone(reset.update(z, z, b)["motionAgreement"])
        with tempfile.TemporaryDirectory() as d:
            summary = state.save(Path(d))
            self.assertTrue((Path(d) / summary["image"]).is_file())
            self.assertEqual(summary["worstTransition"], {"frame": 13, "pixels": 400})


if __name__ == "__main__":
    unittest.main()
