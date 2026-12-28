# Blender detail layers

Choose the smallest set of effects that helps the action read. In a charge, draw the eye toward the hands. On release, send the action away from the body. On impact, leave a reaction in the set after the emitter moves away. For restrained footage, match its restraint.

## Choose the anchor

Add a top-level `layers` array to a take. These are Blender meshes in **Detail layers**, with one collection per entry. Keep shared animation and the main action in `fx`. The optional geometry, surface shaders and compositor settings below belong to the Blender film. The Studio export retains the underlying shared effects.

| Kind | Anchor | Motion and controls | Palette order |
|---|---|---|---|
| `arcs` | One of a world `point`, an actor `socket` or a named `track` | Branching bolts. Set `count`, `radius`, `width` and `hold` (frames per redraw). Use `protect` with an actor ID for face clearance. | Main, branch |
| `ribbon` | Actor `socket` | A tapered strip through previous socket positions. `length` is the number of past frames. `axis` is the width direction in the part's local space. Set half-width with `width`. | Bright edge, body, dark edge |
| `fissures` | World `point` or a `socket` sampled once at the first frame | Cracks spread on a horizontal plane. Use `floor` for the surface Y plus a tiny offset when sampling a sole. Set `grow` in frames, `count`, `radius` and `width`. The dark groove stays until `end`. | Two alternating glows, groove |
| `wake` | Water-level `point` and `to` endpoints | Use a beam core `track` to follow the projected leading edge, or an absolute `arrive` frame for a timed wave. `delay` shifts the local response in frames. | Deep, mid, crest, foam, spray |
| `splash` | Water-level `point` | Radial sheets and detached ballistic droplets. Time the rising wall after the main collision. | Same as wake |

- Use a unique short `id`. Reserve `all` for muting. Frame indices `f` through `end` are inclusive and zero-based. Give each layer at least two frames. Use the [take axes and units](timeline.md). `actor` defaults to the first actor. Get socket names from the chosen [R15](../assets/rigs/R15.json) or [R6](../assets/rigs/R6.json) reference.
- `gain` is a set of increasing [frame, nonnegative multiplier] pairs. It interpolates smoothly and holds the first and last values outside the keys. It affects bolt size, ribbon width, crack glow width or wave height. Use an optional integer `seed` for repeatable variations. A custom `palette` supplies one [hex color, emission strength] pair per slot in table order.
- For both water effects, `life` is each crest's duration in frames. `height` controls lift, `radius` controls outward travel and `count` controls mesh resolution. Start with 60–100 sections. End a wake after the last arrival plus its life to allow the water to fall. These are stylized surfaces. Match the water plane manually and check for intersections with the shoreline.
- A `track` uses the one-based, two-digit index of the source in `fx`. If the beam is second, use `02.beam.heart` at the hands, `02.beam.core` along the shaft and `02.beam.impact` at the hit. The layer's active arcs must fit the source lifetime. Start a wake after the beam leaves dry land, end the path within reach of the tip and avoid perpendicular paths.

## Two examples

A short punch can use these two entries alongside its charge and burst. Change the actor, socket and timing for the actual footage. Extend the visible path through follow-through, then taper it off before the return swing.

```json
[
  {"id":"Coil","kind":"arcs","actor":"Lead","socket":"RightGrip","protect":"Lead","f":10,"end":26,"radius":1.07,"count":4,"gain":[[10,0],[22,1],[26,0.2]]},
  {"id":"Sweep","kind":"ribbon","actor":"Lead","socket":"RightPalm","axis":[1,0,0],"f":20,"end":33,"length":6,"width":0.35,"gain":[[20,0],[23,1],[27,0.84],[33,0]]}
]
```

For a beam crossing water, start with the following entries. In this [beam setup](beam.md), the top of the sea box is at Y = −1.27. Its moving front reaches the target at index 110. A second splash can have a different radius and a longer fall.

```json
[
  {"id":"Gather","kind":"arcs","track":"01.beam.heart","protect":"Lead","f":30,"end":53,"radius":1.32},
  {"id":"Ground","kind":"fissures","point":[0,0.021,0],"f":69,"end":179,"grow":17,"gain":[[69,0.1],[84,1.4],[174,0]]},
  {"id":"Wake","kind":"wake","track":"01.beam.core","point":[0,-1.27,-5.3],"to":[0,-1.27,-31],"f":84,"end":141,"height":2.31,"radius":4.6,"life":28},
  {"id":"Crown","kind":"splash","point":[0,-1.27,-32],"f":110,"end":148,"height":5.2,"radius":9.6,"life":38}
]
```

## Keep the action readable

- To clear eyes in the shot, `protect` projects the named actor's Gaze socket through the animated camera. It tapers an arc as it enters an ellipse near the eyes. Adjust `margin` in studs on that plane, starting at 0.63. Inside a beam event use `"guardEyes":true` for its gathering sparks. Other objects can still cover the face. Inspect the actual shot and trim layer ranges around eye close-ups.
- To texture the beam and moving plasma, set top-level `"flow":true`. For a rippled surface use `"ocean":true` and `"ripples":0.23` with a stage box named `Sea`. These shader settings are independent of the mesh layers. Lower `bloom` if the core washes out. Adjust the Fog Glow threshold in the Compositor if unrelated props bloom.
- Put the hit sound on the contact frame. Give water its own `surf` cue when the spray rises. Allow time for the wash to decay. Inspect the muted picture and listen separately before judging the combined result.

## Edit and compare

The meshes use [absolute shape keys](https://docs.blender.org/manual/en/4.5/animation/shape_keys/workflow.html). In Object Data Properties, scrub Evaluation Time or edit a single shape without changing vertex count. The Copy Location constraint on an attached arc keeps its origin live. Historical sweeps, projected visibility, captured impacts and water timing are sampled. Rebuild after a camera or pose change. Long, dense layers increase file size. Keep them inside the visible shot.

```text
python scripts/render.py demo --frames 49 75 93 115 144 --width 720 --samples 6 --folder with
python scripts/render.py demo --frames 49 75 93 115 144 --width 720 --samples 6 --folder without --mute all
python scripts/render.py demo --frames 115 144 --width 720 --samples 6 --folder water-check --mute Crown Foam
```

These render switches leave the saved project unchanged. Use the layer IDs from the actual take. To omit mesh layers during a build use `--no-layers`. Recheck that the original animation still communicates direction and contact. See [film comparison commands](build.md#blender-only-production-and-review) for source alignment and before-and-after video.

## Further reading

[Riot's visual effects lesson](https://www.riotgames.com/en/artedu/visual-effects) discusses action clarity, restraint and character identity. Apply that by keeping the most luminous area near the active contact and staggering the secondary effects. The [Blender Glare manual](https://docs.blender.org/manual/en/4.5/compositing/types/filter/glare.html) explains how brightness selection and spread interact. Test the core at delivery resolution before adjusting the surrounding glow.
