"""Exercise strike clocks, live release anchors and rig-specific remapping."""

import json, sys, tempfile, unittest, wave
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bpy  # noqa: F401
import numpy as np
import detail, motion, effects, kinetic, layers, performance, sound, replay


def take(rig="R15", tier=4, profile="auto", config=None):
    t = json.loads((ROOT / "assets/template.json").read_text())
    t.update(frames=32, rig=rig, optimize=profile, detail=tier)
    a = t["actors"][0]
    for f, arm in [(5, -28), (12, 87), (23, 0)]:
        a["keys"].append(dict(f=f, p=[0, 2.79, 0], pose={"RightUpperArm": [arm, 0, 0]}))
    t["strikes"] = [
        dict(
            id="Arc",
            actor="Lead",
            f=0,
            drive=5,
            hit=12,
            recover=23,
            end=30,
            hold=2,
            snap=0.5,
            form="fist",
            floor=0,
            kick=0.7,
        )
    ]
    if config:
        t["strikes"][0].update(config)
    return t


def build(t):
    args = SimpleNamespace(
        tier=None, animation_tier=None, vfx_tier=None, sfx_tier=None, optimize=None, secondary=None
    )
    return detail.compile_take(t, args)


def play(t):
    frames = motion.sample(t, t["rig"])[2]
    return frames, effects.build(t, t["rig"], frames)


class Kinetic(unittest.TestCase):
    def test_clock_and_cut(self):
        t = take()
        t["camera"].append(dict(t["camera"][0], f=15, cut=True))
        t["actors"].append(dict(deepcopy(t["actors"][0]), id="Other"))
        tt = build(t)
        seq, _ = play(tt)
        del t["strikes"]
        old, _ = play(build(t))
        e = tt["strikes"][0]
        ramp = [kinetic.clock(e, i) for i in range(32)]
        self.assertEqual(ramp, sorted(ramp))
        self.assertEqual([ramp[f] for f in (5, 12, 13, 14, 23)], [5, 12, 12, 12, 23])
        self.assertLess(ramp[10], 10)

        def hand(s, i, id="Lead"):
            return s[i]["actors"][id]["body"]["RightHand"]

        self.assertEqual(hand(seq, 14), hand(old, 12))
        self.assertEqual(hand(seq, 23), hand(old, 23))
        self.assertEqual(hand(seq, 14, "Other"), hand(old, 14, "Other"))
        self.assertNotEqual(seq[12]["cam"], old[12]["cam"])
        self.assertEqual(seq[15]["cam"], old[15]["cam"])

    def test_socket_and_trajectory(self):
        for rig in ("R6", "R15"):
            t = build(take(rig))
            seq, tracks = play(t)
            bank = {d["name"]: d for d in tracks}
            src = bank["RX.Arc.Source"]
            self.assertEqual(src["follow"], "Right Arm" if rig == "R6" else "RightHand")
            front = bank["RX.Arc.Front"]
            self.assertEqual(front["release"]["part"], src["follow"])
            report = performance.report(t, seq, tracks)
            self.assertLess(report["audit"]["Arc"]["flightError"], 0.00002)
            self.assertEqual(report["audit"]["Arc"]["holdDrift"], 0)
            view = replay.collect(t, motion.layout(rig), seq, tracks, {"hits": []})
            self.assertEqual(view["events"][12][0], 5)
            front["keys"][3][0][0] += 0.03
            with self.assertRaisesRegex(ValueError, "detached"):
                performance.report(t, seq, tracks)

    def test_part_and_pulse(self):
        t = build(
            take(
                "R6",
                config=dict(part="RightFoot", offset=[0.1, -0.15, 0], r6offset=[0, -0.95, 0], form="pulse"),
            )
        )
        seq, tracks = play(t)
        self.assertEqual(kinetic.mount(t["strikes"][0], "R6")[0], "Right Leg")
        self.assertFalse(any("Plate" in q["name"] for q in tracks))
        self.assertTrue(any("Front" in q["name"] and q["shape"] == "ball" for q in tracks))
        self.assertEqual(len(performance.report(t, seq, tracks)["curves"]), 3)

    def test_mesh_and_budget(self):
        for form in ("fist", "pulse"):
            t = build(take(config=dict(form=form, direction=[0, 1, 0])))
            seq, tracks = play(t)
            bank = {q["name"]: q for q in tracks}
            for d in t["layers"]:
                sample = layers.sampler(d, t, bank, seq)
                frames = [sample(i) for i in (d["f"], (d["f"] + d["end"]) // 2, d["end"])]
                self.assertTrue(frames[0].faces)
                for other in frames[1:]:
                    self.assertEqual(frames[0].faces, other.faces)
                    self.assertEqual(frames[0].slots, other.slots)
                    self.assertTrue(np.isfinite(np.array(other.points)).all())
            self.assertTrue(bank["RX.Arc.Front"]["studioProxy"])
            t.pop("layers")
            self.assertFalse(any(q.get("studioProxy") for q in play(t)[1]))
            low = build(take(profile="mobile"))
            fs, smaller = play(low)
            self.assertLess(len(smaller), len(tracks))
            self.assertIn("Arc", performance.report(low, fs, smaller)["audit"])

    def test_fx_and_sound_tiers(self):
        tiers = []
        for k in range(1, 5):
            t = build(take(tier=k))
            seq, tracks = play(t)
            kinetic.score(t, seq)
            self.assertTrue(any(q["name"] == "RX.Arc.Front" for q in tracks))
            tiers.append((len(t["sfx"]), len(t["layers"])))
            self.assertEqual(next(q["f"] for q in t["sfx"] if q["name"] == "Arc_Drive"), 12)
        self.assertTrue(all(x[0] < y[0] for x, y in zip(tiers, tiers[1:])))
        self.assertEqual([x[1] for x in tiers], [0, 2, 4, 4])
        for cue in t["sfx"]:
            samples = sound.design(cue, 48, ROOT)
            self.assertTrue(np.isfinite(samples).all())
            self.assertGreater(np.max(abs(samples)), 0.001)

    def test_moving_stereo(self):
        t = build(take())
        cue = dict(name="Sweep", kind="slipstream", duration=1, f=0, panKeys=[[0, -1], [23, 1]])
        t["sfx"] = [cue]
        with tempfile.TemporaryDirectory() as path:
            dest = Path(path)
            sound.mix(t, dest, dest)
            with wave.open(str(dest / "audio/mix.wav")) as w:
                raw = np.frombuffer(w.readframes(48000), "<i2").reshape(-1, 2)
            first, last = np.mean(abs(raw[:6000]), axis=0), np.mean(abs(raw[-6000:]), axis=0)
            self.assertGreater(first[0], first[1])
            self.assertGreater(last[1], last[0])
            (dest / "bad").mkdir()
            cue["panKeys"].reverse()
            with self.assertRaisesRegex(ValueError, "panKeys"):
                sound.mix(t, dest, dest / "bad")

    def test_validation(self):
        for bad in (
            dict(hold=11),
            dict(direction=[0, 0, 0]),
            dict(hit=5),
            dict(drive=5.4),
            dict(form="unknown"),
            dict(colors=[]),
            dict(wrong=True),
        ):
            with self.assertRaises(ValueError):
                build(take(config=bad))
        t = take()
        t["strikes"].append(dict(t["strikes"][0], id="Other"))
        with self.assertRaisesRegex(ValueError, "overlap"):
            build(t)


if __name__ == "__main__":
    unittest.main()
