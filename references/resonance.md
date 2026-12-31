# Resonance · v0.5

Use these optional controls independently. A glance or a loose sash works on a quiet idle. A beam works without a face or an ocean. Decide what the viewer should see first. Inspect the shot at speed and step across the pose, the reaction and its recovery.

## Small test take

Run this Python from the skill folder with an unused `../test.json` path. It adds a paired grip, blink, cloth and two traveling waves to the [neutral template](../assets/template.json). Use the [build environment](build.md) to compile it. All source frames start at zero.

```python
import json
from pathlib import Path

t = json.loads(Path("assets/template.json").read_text(encoding="utf8"))
t.update(frames=38, detail=4, compactStudio=True)
a = t["actors"][0]
a["keys"].append(dict(f=18, p=[.35, 2.75, .1], pose={"UpperTorso": [0, 25, 0]}))
for key in a["keys"]:
    key["grips"] = {"Right": [.6, .1, -1.48], "Left": [-.6, .1, -1.48]}
a["expression"] = dict(target=[.5, 3, -14], keys=[
    dict(f=0, blink=0), dict(f=5, blink=0), dict(f=7, blink=1),
    dict(f=10, blink=0, light=1, focus=.8), dict(f=20, light=.15)
])
a["streamers"] = [dict(part="UpperTorso", offset=[.4, .6, .7], length=2.2,
                       links=6, backstop=.52, keys=[dict(f=9, z=0),
                       dict(f=12, z=75), dict(f=15, z=8)])]
t["stage"] = [dict(name="Sea", p=[0, -.15, -6], size=[42, .3, 42], color="071D3C")]
t["camera"] = [dict(f=0, eye=[14, 7, 3], at=[0, 2.7, -6], fov=48)]
t["fx"] = [dict(kind="beam", actor="Lead", f=1, fire=10, hit=18, boost=20,
                stop=27, end=33, to=[.5, 3, -14],
                resonance=dict(water=0, shore=1.5, surgeFrames=5))]
Path("../test.json").write_text(json.dumps(t), encoding="utf8")
```

```sh
python scripts/build.py ../test.json ../test-project --rig R15
python scripts/check.py ../test-project
```

Choose another output directory for `--rig R6`. The test is short. Leave extra frames after the action for the cloth, water and audio to settle on a finished shot.

## Face and costume

- Add `expression` to an actor with a blank face. Remove any painted eyes or fixed facial extras first. The marks follow `Head`. Fit `offset` (default `[0,0,-0.57]`) and `scale` in profile. Use six-digit RGB strings for `ink`, `iris` and `shine`. The marks appear in the film and cutscene. Set `onMove: true` only when the gameplay avatar has room for them.
- Key `blink`, `focus`, `open`, `grit`, `light` and `track` from 0 to 1. Use −1 to 1 for `brow` and manual pupil `x` and `y`. Supply a world `target` or `{"actor":"Other","socket":"Gaze"}`. With a target, `track` defaults to 1. Set it to 0 to look around by hand. This moves the pupils. Key the head and torso for a large turn.
- Each channel eases independently from its initial value to its first key, then holds after the last key. Give it a key at the start of a hold and another just before the change. A closed lid masks the light. The graph shows the authored light control.
- A `streamers` entry needs a body `part` and local `offset` in studs. R6 remaps the part and can use a separate `r6offset`. Choose `links` (2–20), `length` (0.15–15), `width` (0.01–2), `color`, optional `tip` color and `roll` in degrees. Disable the [beam](beam.md) option `wind` to avoid a second scarf. Streamers follow the move unless `onMove` is false.
- The solver pins the first point, advances the chain in world space and projects each link back to length. Set a rest `axis`, `gravity` and baseline `wind` vector. Keys `x`, `y` and `z` add world acceleration in studs/s² (−250 to 250). Vary `flutter` and `phase` between tails. Set world `floor` and optional torso-local `backstop` along +Z. These are simple constraints. Inspect crossings with arms, props and the body, especially at direction changes.

## Beam and surface

Add `"resonance": {}` to a beam. Keep `f < fire < hit <= boost < stop < end` within the take. The builder replaces some repeated accent tracks with a traveling front. It uses the two sockets and the actual sampled core. Rebuild after changing poses, speed or the target.

- At VFX tier 2, `mantle` adds a shoulder flare and `water` enables a split wake. At 3, `conduit` wraps the beam and `nova` curls around the hit. Showcase increases mesh detail. Disable individual accents with `false`. Adjust `scale` for the mantle. The optional `palette`, `oceanPalette` and `novaPalette` customize the Blender layers.
- `water` is the Y coordinate of an existing flat surface. Leave it out on dry land. Set `shore` to the dry distance from the source along the horizontal shot, leaving water before the target. `height` and `radius` shape the wake in studs. `surgeFrames` sets how long the second wave takes to reach the target after `boost`. Allow it to arrive before `stop`. The first crest follows the beam tip. These are directed waves for a flat surface.
- The SFX tier controls pressure, induction, pinch, flight, impact, echo and whitewater. Adjust `db` for this group or set `sound` to false to score it manually. Keep a quiet interval before release.
- Studio uses simpler geometry for the mantle, ring and foam. Foam stays in the cutscene unless `scenery` is false. Recheck the move on the intended terrain. Inspect the host avatar, quality settings and approved sound IDs in Studio.

## Verify and compare

Read `performance.json` for pin error, gaps, changes in link length, beam separation, target drift and water arrival times. A missing numeric channel can mean that the control never activates. In the [replay](showcase.md), jump to a peak or drag the graph, then inspect the frame before and after. Blender and the replay display source frame 0 as F001. Use `--before-video` on encode for a compatible earlier cut and press **A** to switch. The graph always describes After.

Mark distant static decorations with `"filmOnly": true` on individual `stage` entries. Blender keeps them and Studio skips them. Keep terrain, landmarks and surfaces that effects touch in both versions. Mobile keeps the charge field, impact rings and three pairs of water jets while dropping small rays and overlapping arcs.

Set top-level `"compactStudio": true` to store repeated effects by reference and shorten pure translations. The player expands the timeline on load. `Studio/timeline-size.json` reports stage counts and serialized bytes. `scripts/check.py` verifies the chosen scenery and decoded keys. Use `budget.json` separately for peak active effect parts. Measure frame rate and memory on the target device.
