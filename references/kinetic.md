# Kinetic · v0.6

Use a `strikes` entry to send an effect from a moving hand, foot or prop. The projection begins at the sampled world position on the chosen frame. It keeps traveling after the limb returns to guard. Any character can have several strikes. Keep each character's drive-to-recovery intervals separate.

## First test

Run this Python from the skill folder with an unused `../test.json` path. It uses the neutral rig and a simple right punch. For a clip, match the poses and mark the release on the source clock first.

```python
import json
from pathlib import Path

t = json.loads(Path("assets/template.json").read_text(encoding="utf8"))
t.update(frames=42, detail=4, compactStudio=True)
t["camera"] = [dict(f=0, eye=[10, 4, -7], at=[0, 2.6, -3], fov=40)]
t["stage"] = [dict(name="Court", p=[0, -.2, -3], size=[24, .4, 24], color="192640")]
a = t["actors"][0]
for f, arm, turn in [(7, -36, -21), (12, 19, 0), (14, 91, 18), (30, 5, 0)]:
    a["keys"].append(dict(f=f, p=[0, 2.74, 0],
        pose={"UpperTorso": [0, turn, 0], "RightUpperArm": [arm, 0, 8]},
        r6={"Torso": [0, turn, 0], "Right Arm": [arm, 0, 8]}))
t["strikes"] = [dict(id="Launch", actor="Lead", socket="RightPalm", form="fist",
    f=1, drive=7, hit=14, recover=30, end=39, snap=.35, hold=2,
    direction=[0, 0, -1], travel=5, duration=18, floor=0, kick=.65)]
Path("../test.json").write_text(json.dumps(t), encoding="utf8")
```

```sh
python scripts/build.py ../test.json ../fist-r15 --rig R15
python scripts/check.py ../fist-r15
python scripts/build.py ../test.json ../fist-r6 --rig R6
python scripts/check.py ../fist-r6
```

## Direct a strike

1. Key the load, turn, extension and recovery in `actors[].keys`. Inspect the silhouette from both camera angles. `strikes` modifies existing motion. A stationary rig still needs poses.
2. Choose the release point. Use a named `socket` such as `RightPalm` or `LeftSole`, or use `part` and a local `offset`. The offset replaces the socket's default offset. Use `r6offset` for the rigid limb. To throw a pulse from the tip of a weapon, use its carrying part and the tip's local offset. Set `form` to `pulse` for a compact projectile or `fist` for a segmented gauntlet.
3. Choose a unique, short alphanumeric `id` starting with a letter and set `actor`. Use zero-based frames in the order `f ≤ drive < hit < recover ≤ end`. `f` starts the charge. `hit` is the instant of release. The projectile finishes at `hit + duration`, independent of the recovery. Allow at least two frames for flight and time for the tail to settle.
4. `snap` (0–1) delays the early drive and accelerates the extension. `hold` adds whole frames at the hit. The pose catches up at `recover`. Camera time, sound, secondary motion and environmental response continue throughout the hold. Both timing controls default to zero. Leave them at zero to preserve reference motion. Do not add a second hold over a keyed freeze. Check `holdDrift` when combining this with foot or grip constraints.
5. Set a world `direction` for the shot, or omit it to use the displacement from drive to hit. For a stationary source the fallback is the part's local −Y. Set `travel` in studs, `duration` in frames, `radius` as the size multiplier and `roll` in degrees. Forward travel uses a decelerating curve. Check the front from the launch angle and the reverse angle.
6. Add `floor` at the Y of an existing level surface to lift two rows of tiles under the wake. This stages temporary geometry and assumes a flat surface. It does not detect contacts, modify terrain or implement gameplay damage. Tiles stay in the cutscene unless `scenery` is false. Use `kick` from 0 to 2 for a short camera recoil ending at the next cut. Keep it zero for a locked camera.
7. Override `colors` with eight six-digit RGB strings in order from base armor, blue panels, energy, rim, hot core, warm accent and secondary accent to stone. Protect the face and avoid aligning the halo with the head. Check the leading knuckles at the widest point of the arc. For tight shots, reduce `radius` or rotate the wrist with `roll`.

## Tiers and audio

Core retains the source, flight and pressure ring. Action adds coil geometry and the shaped projection. Cinematic adds arcing trails, shards and optional pavement. Showcase increases trail density and adds reflected hits and settling sounds. Studio uses a smaller set of animated parts. The mobile profile keeps the moving front, simplified hand and selected plates. The fully detailed mesh lives in Blender.

The release uses the peak speed of the lead-in to tune the strike. The flyby follows the projection across the stereo image. Change the group's `db` or set `sound` to false for custom effects. Any sound can use `"panKeys": [[12,-0.8],[18,0],[26,0.8]]` in absolute take frames. Keys must increase, with pan between −1 and +1. The mix interpolates gains at audio sample rate. Studio needs approved sound IDs for the rendered stereo cues or mix.

## Check the result

- Start with `--blocking` for poses alone. Use the [build guide](build.md) to render the final take. `scripts/check.py` reads the saved transforms and verifies the release, path and measured report. `performance.json` reports socket error, trajectory error, hold drift, direction and peak speed per strike.
- Open the [replay](showcase.md), select the front or hand, pause on Release and step with the arrows. Compare the speed peak with the pose-time hold. The distance curve holds its final value after the front disappears.
- For a remake, add `--before-video old.mp4 --embed-replay` when encoding. Use the same frame rate and duration. Press **A** to switch cuts, or **W** and drag to wipe between them. The selected cut supplies sound. Pause to inspect matching frames. The graph and motion paths always describe After. Reframe deliberately when the cameras differ.
