"""Offline guard, edge, contact and safe replay regression tests. Run with Python and bpy."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import blades
import bpy  # noqa: F401
import combat
import contact
import detail
import guard
import replay
from effects import build
from layers import Drawing
from mathutils import Vector
from motion import sample


def study(t, tier=4):
    options = SimpleNamespace(
        tier=tier,
        animation_tier=None,
        vfx_tier=None,
        sfx_tier=None,
        secondary=None,
        optimize=("mobile", "balanced", "full", "auto")[tier - 1],
    )
    t = detail.compile_take(t, options)
    parts, _, poses = sample(t, t["rig"])
    return t, parts, poses


class Showcase(unittest.TestCase):
    def test_pair(self):
        for tier in range(1, 5):
            with self.subTest(tier=tier):
                t, parts, poses = study(guard.pair(), tier)
                report = contact.report(t, parts, poses)
                self.assertFalse(report["nearCamera"])
                data = replay.collect(
                    t, parts, poses, build(t, t["rig"], poses), report
                )
                self.assertTrue(
                    all(len(p) == 2 for f in data["cuts"] for p in data["pos"][f])
                )
                self.assertEqual(len(data["legend"]), 3)

    def test_swept_saber(self):
        for rig in ("R15", "R6"):
            t, _, poses = study(combat.create(["slash", "backcut"], "saber", rig))
            strokes = [d for d in t["layers"] if d["kind"] == "blade"]
            self.assertEqual(len(strokes), 2)
            for d in strokes:
                spec = blades.definition(d, t)
                at = blades.study(d, t, poses)
                for f in range(d["f"], d["end"] + 1):
                    mesh = Drawing()
                    blades.sweep(d, f, mesh, at, 0.7, None)
                    body = poses[f]["actors"][d["actor"]]["body"]
                    for i, end in ((0, "near"), (4, "far")):
                        actual = mesh.points[i]
                        desired = body[spec["part"]] @ Vector(spec[end])
                        self.assertLess((actual - desired).length, 0.00025)

    def test_lens(self):
        t, _, poses = study(guard.pair())
        actor = t["actors"][0]
        prop = next(
            d
            for d in actor["extras"]
            if d.get("role") == "weapon" and d.get("rig") == "R15"
        )
        frame = poses[19]
        from motion import tr

        frame["cam"] = frame["actors"][actor["id"]]["body"][prop["part"]] @ tr(
            prop["p"]
        )
        self.assertTrue(list(contact.lens_crossings(t, [frame])))

    def test_offline_page(self):
        evil = "</script><img src=x onerror=alert(1)>"
        t, parts, poses = study(combat.create(["block"], "knife", shield="buckler"))
        t["replay"] = {"title": evil, "chapters": [[0, evil, evil]]}
        with tempfile.TemporaryDirectory() as dirname:
            root = Path(dirname)
            replay.analyze(root, t, parts, poses, [])
            film = root / "a #1.mp4"
            film.write_bytes(b"placeholder")
            replay.write(root, film)
            page = film.with_suffix(".html").read_text(encoding="utf8")
            self.assertIn('src="a%20%231.mp4"', page)
            self.assertNotIn(evil, page)
            self.assertEqual(page.count("</script>"), 1)
            self.assertNotIn("__DATA__", page)
            with self.assertRaises(FileExistsError):
                replay.write(root, film)
            t["replay"]["chapters"] = [[1, "Late", ""]]
            with self.assertRaises(ValueError):
                replay.chapters(t, [0])

    def test_neutral(self):
        for rig in ("R15", "R6"):
            src = json.loads((ROOT / "assets/template.json").read_text(encoding="utf8"))
            src["rig"] = rig
            t, parts, poses = study(src)
            self.assertEqual(len(poses), t["frames"])
            self.assertFalse(t.get("fx") or t.get("sfx"))
            self.assertEqual(len(t["actors"][0]["keys"]), 1)


if __name__ == "__main__":
    unittest.main()
