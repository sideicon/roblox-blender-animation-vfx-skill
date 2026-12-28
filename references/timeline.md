# Author a take

Write UTF-8 JSON. The first visible frame has index 0. Blender and PNG names add 1. Every event uses the same zero-based clock. Work in Roblox studs with +Y up, +X toward the character's right and −Z forward at rest. The Blender conversion is (x, −z, y). Angles are degrees, applied as intrinsic XYZ. Use explicit turns through intermediate angles for spins beyond 180°.

```json
{
  "name": "Guard",
  "rig": "R15",
  "fps": 24,
  "frames": 24,
  "size": [1280, 720],
  "camera": [
    {"f": 0, "eye": [6, 3, -8], "at": [0, 2.6, 0], "fov": 35}
  ],
  "actors": [{
    "id": "Lead",
    "origin": [0, 3, 0],
    "keys": [
      {"f": 0, "p": [0, 3, 0]},
      {"f": 9, "p": [0, 3, 0], "pose": {"RightUpperArm": [24, 0, 12], "RightLowerArm": [76, 0, 0]}, "r6": {"Right Arm": [54, 0, 12]}, "ease": "hold"},
      {"f": 14, "p": [0, 3, 0], "pose": {"RightUpperArm": [24, 0, 12], "RightLowerArm": [76, 0, 0]}, "r6": {"Right Arm": [54, 0, 12]}},
      {"f": 23, "p": [0, 3, 0]}
    ]
  }],
  "marks": [{"f": 9, "name": "Guard"}],
  "stage": [{"name": "Ground", "p": [0, -0.1, 0], "size": [25, 0.2, 25], "color": "46526B"}]
}
```

Copy [the neutral template](../assets/template.json) to start with one key.

## Shot and performance data

- Set `size` to positive even pixel dimensions. A take has `frames` samples at a constant `fps`. For a reference segment of length D, use round(D × fps). Start every actor and camera track at 0, then use strictly increasing integer indices through at most frames − 1. End poses hold. A key's outgoing `ease` is smooth by default, with `linear`, `in`, `out`, `hold`, `sine`, `smoother`, `accelerate`, `brake` and custom cubic Bézier timing available. See [segment timing](combat.md#segment-timing). Each pose is complete. Omitted joint angles return to rest. For a freeze, copy the contact pose to the last held frame.
- Camera `eye` and `at` are world positions. `fov` is vertical degrees. `roll` defaults to 0. Put `"cut": true` on the first frame after a cut. Key the preceding frame to finish any outgoing move. Use the same cut on actors that change location instantly. Use short, decaying displacement for a shake only where supported by the clip.
- Use one actor per distinct ID. `p` is the root center, normally three studs above the floor. `r` rotates the whole actor. `origin` and `yaw` describe the neutral placement used when playing a move on a different character. Origin defaults to the first root position. Set origin explicitly for starts in a crouch or jump. Keep camera and arena placement out of the gameplay root motion.
- Pose names follow body parts. Use LowerTorso → UpperTorso → Head, UpperTorso → RightUpperArm → RightLowerArm → RightHand, LowerTorso → RightUpperLeg → RightLowerLeg → RightFoot and matching Left names. For R6 use Torso, Head, Right Arm, Left Arm, Right Leg, Left Leg. The R6 conversion uses proximal rotations. Supply a key's `r6` pose overrides and `r6p` root position to recover important silhouettes and floor contact. Inspect R6 separately.
- For planted R15 legs, add `"feet":{"Right":[0.55,0.35,0.25],"Left":[-0.55,0.35,-0.25]}` to the actor. These are world ankle targets. Override a moving foot in individual keys' `feet` fields with lift, travel and landing targets. The solver takes precedence over leg rotations for enabled sides. Keep hip-to-ankle reach within 1.67 studs. Adjust the pelvis if the solver clamps. For airborne action omit feet and pose the legs directly.
- For a stationary R6 stance, the actor can specify `"r6stance":{"Right":[0.68,0.47],"Left":[-0.68,-0.47],"floor":0}`. These are world X,Z foot targets. The solver rotates the rigid legs and sets root height by the lowest sole. Keep the hips level for two planted feet. For a grounded step, key the two `r6stance` X,Z targets on individual keys and keep a neutral stance on the actor. Omit the solver for airborne motion and independently swung legs. Use `r6at` and `r6fov` in a camera key to compensate for the more upright shape.
- Actor `palette` accepts six-digit sRGB hex fields `skin`, `shirt`, `sleeve`, `legs`, `shoe`. Use `extras` for face, clothes, hair and handheld props. Each has `name`, `part`, local center offset `p`, `size`, `color` and optional `r`, `glow`, `shape` (box or ball), `bevel`, `rig` restriction and `r6p`. For a held blade, place the hilt at the grip and define a separate tip offset for trails. For a thrown prop, sample its transform at release and animate an independent track.
- Stage pieces use the same fields in world space, without `part`. Optional `sky` is a Blender world color. Optional `lights` describes Blender area lights with `name`, `at`, `target`, `power`, `size`, `color`. Use matching shapes and lighting cues in Studio. Cycles, bevels and compositor glow are renderer-specific.

## Effects and sound

Each `fx` entry has `kind`, inclusive `f` and `end` (at least two samples), and optionally `actor` (first by default), `part` (RightHand), local `offset`, `r6offset`, `scale`, `color`, `core`, `accent` and shard `count`. Check attachment plus offset against the actual rig. Separate these behaviors.

| Type | Space and timing |
|---|---|
| charge | Local rings, core and sparks follow the emitter's position and rotation. End as energy transfers. |
| trail | Joins prior samples of the emitter in world space. `length` controls history in frames. Continue through the follow-through. |
| burst | Capture the contact point on the first frame or supply a fixed world `point`. The flash, ring and shards stay at contact. Rotate the ring with `r`. |
| debris | Launch chips from the captured point into gravity. Reuse a fixed `point` for delayed secondary pieces. |
| bolt | Launch from a sampled socket or fixed point toward world `to`. Set a separate impact event on arrival. |
| beam | Track two sockets, charge, launch, sustain and hit a fixed target. See [beam mechanics](beam.md) for grips, beam timing, the optional breakable gate and secondary effects. |

For optional Blender `layers`, hand sweeps, surface textures and wakes, see [the layer guide](layers.md). Use `"guardEyes": true` inside a beam event to taper gathering sparks near the projected gaze.

Set `"light": true` on a charge to light the moving socket or on a burst to light the captured point. A world position array instead places the Blender spill light at a fixed position. Studio uses the visible core as a light source. Extend `scripts/effects.py` in the project to create different geometry or materials. Keep each track's samples consecutive. Check that the silhouette reads without effects, then adjust scale and brightness so the hit still reads.

Use `marks` for named events and `sfx` for distinct layers. For example, place a rising rush before the strike, a low body hit and short crack exactly at contact, then stagger debris and space decay. For quiet scenes choose appropriate bespoke Foley. Avoid a canned hit on every cut.

```json
[
  {"name":"Swing","kind":"rush","f":4,"duration":0.28,"db":-12,"pan":-0.15},
  {"name":"Impact","kind":"hit","f":9,"duration":0.43,"db":-3},
  {"name":"Detail","file":"cloth.wav","f":11,"db":-15}
]
```

- Each cue needs a unique filename-safe `name` beginning with a letter and an onset frame `f`. A synthesis cue takes a `duration` in seconds and a `kind` of rush, charge, hit, step, crack, debris or tail. Or provide an original or authorized 16-bit PCM mono/stereo WAV via `file` relative to the take. Trim lead-in first. Design new recordings or generate original effects if these sounds do not suit the action.
- `db` sets relative peak level, `pitch` is a positive factor, `pan` ranges from −1 to 1. `seed` at the take level controls repeatable variations. The mixer scales all stems together, fades the ends and truncates to the video. Preserve decay when timing allows. For multiple actors, label isolated move sounds with `actor`.
- Assign approved Roblox audio IDs via cue `asset_id` strings or a top-level `mix_id`. A full mix plays instead of individual cues. Leave unknown IDs blank. For independent moves in a multi-actor scene prefer per-cue IDs. Camera and visual tracks play locally. Do not infer multiplayer gameplay from client playback.
- For energy effects use `reactor`, `static`, `lock`, `vacuum`, `cannon`, `jet`, `plume`, `pass`, `collapse` and `aftershock`. `tide` provides a soft stereo wind bed. Use `surf` for a short, breaking wave with a separate wash and scattered droplets. Keep the layers separate for revision.
