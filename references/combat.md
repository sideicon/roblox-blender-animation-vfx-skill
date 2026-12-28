# Weapon and movement studies

For original choreography, generate a study, edit its JSON and build it into a new project. For a reference, use these poses for ideas. Keep the observed timestamps, handedness, contacts and lens. Start at the true grip and the visible edge. Long handles need a second point at the striking face.

```text
python scripts/combat.py slash,duck,backcut duel.json --weapon saber
python scripts/combat.py sweep,thrust,slash pole.json --weapon glaive
python scripts/combat.py block,deflect,bash,slash guard.json --weapon saber --shield kite
python scripts/combat.py parry,sweep axe.json --weapon axe --rig R6
python scripts/combat.py backstep,thrust reach.json --weapon spear
python scripts/combat.py slash,smash heavy.json --weapon maul --strength 1.1
python scripts/combat.py hook,left,uppercut,palm brawl.json --burden 1.2
python scripts/combat.py heave lift.json --weapon case --mass 4 --strength 0.9
python scripts/build.py duel.json review --blocking
python scripts/trace.py review paths --size 640 360
python scripts/build.py duel.json master --tier 4 --optimize auto
python scripts/check.py master
```

Use the [render commands](build.md) to make the film. The generator defaults to R15 and Showcase at 24 fps. It writes new files only. Pick one prop per sequence. Use commas without spaces.

| Action | Purpose | Compatible gear |
|---|---|---|
| `slash`, `backcut` | Descending draw and rising return with opposite leads | knife, saber, axe, spear, glaive, maul |
| `thrust`, `sweep` | Extend along the weapon or rotate across the horizontal plane | Same six |
| `smash`, `parry` | Overhead drive or a short redirection with a catch | Same six |
| `left`, `right`, `backstep`, `duck` | Side steps, retreat or drop and rise | Any load |
| `hook`, `uppercut`, `palm` | Rotating, rising or direct hand strikes | none |
| `block`, `deflect`, `bash` | Brace, turn a strike aside or send the shield forward | knife, saber or axe with `--shield buckler` or `--shield kite` |
| `heave` | Load the hips, raise a carried case and settle | case |

The default weapon hand is the right. A shield travels on the left arm. On R15 the spear and glaive use both wrists. R6 approximates the reach using rigid arms. The [fight and replay guide](showcase.md) covers guards, blade geometry and paired testing. A chain returns to guard between beats. For a flow combo, carry the previous follow-through into the next load, adjust the bridges and retime marks, camera, effects and sound together. Use the true grip constraint for a supplied two-handed weapon. Use `contacts.json` to locate overlapping equipment on opposing actors and edit the poses to change the outcome. For a miss remove the hit cues and anchor only the air movement.

## Weight and resistance

Regenerate with the controls below to change the motion. The output `gear` and `beats` record the settings and resulting phase times. Editing that metadata alone does not regenerate keys.

| Option | Meaning |
|---|---|
| `--mass 0.05…12` | Relative weight of the item |
| `--reach 1.2…5.5` | Grip to tip in studs. Allow at least 3.5 for the glaive and 3 for the spear. |
| `--balance 0.05…1` | Center of mass along the reach. A larger value increases resistance to turning |
| `--drag 0…3` | Extra resistance for broad surfaces |
| `--strength 0.25…4` | How readily the performer moves the load |
| `--burden 0…12` | Added effort from armor, baggage or fatigue, including empty-handed actions |

Keep the prop fixed and compare `--balance 0.2` with `--balance 0.9`. Compare a wide swing and straight thrust using identical settings. Turning cost weights mass times squared distance from the grip. Linear cost follows mass and burden more closely. The bounded response shapes load time, stance depth, counter-turn, carry and braking. This is an animation control inspired by [rotational inertia](https://openstax.org/books/college-physics/pages/10-3-dynamics-of-rotational-motion-rotational-inertia). Use relative values. A balance change can represent internal ballast without changing the visible housing.

Check the take dry, first from the film camera and then in profile. Follow the hip before the shoulder, the elbow before the tip and the free arm during braking. A large head can hit the floor even when its center clears. Check `paths/points.json` for `minPropFloor` and `croppedFrames`. The floor check uses oriented box corners against Y=0. Inspect the back edge, body intersections and set clearance manually. A negative value calls for a higher low pass or a different weight shift. Extreme proportions may need new keys.

Combat study uses `fitFrame: 0.91` to widen the lens once per shot if the projected body or prop boxes exceed 91% of the frame. This leaves room for the highest point between keys. Effects, scenery and occlusion are outside that estimate. In original axe, maul and case studies, `guardEyes: true` also tries neighboring camera angles around the origin if a prop obscures the eyes. It selects one orbit offset per shot and favors the existing side. Use only with `fitFrame` for an original centered study. Omit this field for footage matches and intentional close-ups. R15 interpolates ankle targets. R6 supports key-level `r6stance` X/Z targets on an actor with a neutral `r6stance`. Its rigid legs approximate a step and align the lowest sole. Inspect support changes during wide dodges.

Run `python scripts/audit.py matrix.csv --tiers 1 2 3 4` to sample all standard combinations. Limit the run with `--weapon axe --rig R6`. Check the worst floor, framing and R15 ankle and support-hand errors. Review `bothEyesBehindProp` and `oneEyeBehindProp` separately. A brief crossing is often natural. A sustained obstruction calls for a different azimuth, stance or prop orientation. This check uses box intersections, so inspect real geometry and effects too.

## Segment timing

Each key's `ease` controls its outgoing segment for the body or camera. A cut overrides it. Try these choices against real frame spacing.

- Use `sine` for a soft weight shift or `smoother` for a settled stop with zero endpoint acceleration.
- Let the hips lead the arm. Use `in`, `accelerate` or a cubic array such as `[0.32,0.06,0.71,0.52]` through the load. The array gives x1, y1, x2, y2 in the unit square. The sampler inverts the time curve.
- Use `linear` through the fastest crossing to carry speed past intermediate keys. Repeating a smooth ease on every breakdown can make the tip hesitate. For a hard stop, key the contact with `hold`, then duplicate it at the end of the hold. Preserve a glancing pass without a freeze.
- Use `out`, `brake` or an authored overshoot and separate return for deceleration. Place secondary pins on support changes and locks over measured contact intervals. Keep stepped or irregular timing where visible in the source.

This sequence draws on [Animation Mentor’s breakdown of body mechanics](https://www.animationmentor.com/blog/animation-tips-tricks-what-makes-or-breaks-a-good-body-mechanics-shot/) and [Blender’s interpolation guide](https://docs.blender.org/manual/en/4.0/editors/graph_editor/fcurves/properties.html). The builder samples each frame before export so the camera and Studio playback share the same authored timing.

## Effects and Foley

Use [visual hierarchy](https://www.leagueoflegends.com/en-us/news/dev/clarity-in-league/) to reserve the brightest and loudest beat for contact. The same mount in `armory.py` drives the mesh, grip, edge, tip and trails on each rig. For custom props author equivalent local offsets, using the attachment principle in [Roblox’s trail guide](https://create.roblox.com/docs/effects/trails). Studio uses a native Trail between the same two points as the Blender blade surface.

- Use `blade` for a visible cutting edge. Set the `near` and `far` endpoints on the same rigid part. Use `ward` for the pulse that moves with the shield boss. Pair `board` with a pitched `steel` onset and delayed `rattle` for the strap.
- Shared `trail` and Blender `ribbon` accept a positive `velocity` threshold in studs per sample. The width contracts during slow motion. Use ribbon `filaments` from 0 to 6 at Showcase and set `protect` to an actor ID to taper the sheet near the gaze. Inspect full brightness as well as a clean matte.
- `embers` uses the moving anchor through `emitEnd`. Released sparks carry its velocity. Use `echo` on a short dodge and `quake` on a heavy downward impact. Match the floor with a Blender `fissures` layer at the same socket, offset, frame and floor height. Studio uses the shared shock geometry. Keep ground effects off aerial hits.
- `swish`, `cloth`, `steel`, `scuff` and `rattle` are fresh procedural effects. Add `"followSpeed": {"start": 8, "end": 16, "part": "RightHand", "offset": [0,0,-2]}` to a swish or cloth cue to place its envelope peak on the largest measured step. Include `r6offset` for a rigid arm. Keep explicit impact sound starts on the contact frame. Listen to the attack, release and settle separately.
- Run [shadow review](shadow.md) before relying on visual effects. For playback budgets inspect `budget.json` and use [optimization](quality.md) independently of creative detail.
