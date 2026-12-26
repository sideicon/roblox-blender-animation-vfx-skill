# Tidebreak

[Watch the example](../assets/tidebreak.mp4) or open the [source take](../assets/tidebreak.json). This is an original 7.5-second scene for a two-handed energy attack. It includes three brief high-contrast impact cuts. Build with `--soft-cuts` to omit the three impact grades and speed lines.

## Reproduce the example

Use the runtime from [the build guide](build.md) in the skill directory. These commands create an editable scene, individual audio layers and a movie. Omit `--blender-only` to also generate the local Studio package.

```text
python scripts/build.py assets/tidebreak.json demo --rig R15 --blender-only
python scripts/check.py demo
python scripts/render.py demo --width 1280 --samples 8
python scripts/media.py encode demo
```

Use `--rig R6` with a separate destination for the six-part version. Use `--blocking` on the build for a silent timing pass. The example has 180 frames at 24 fps. Its Blender frame numbers are one greater than the indices below.

| Indices | Camera and motion | What to check |
|---|---|---|
| 0–23 | Descend toward the fighter at the edge of the causeway. The stance opens and one heel plants. | Clear feet and a visible weight shift. |
| 24–53 | Arc around the closing hands as the charge builds. | The orb stays centered between the two grips. |
| 54–67 | Push into the eyes. | Narrow the gathering particles so they cannot cross the face. |
| 68–82 | Bank into the windup, compress the charge and drive the shoulders forward. | Preserve both hands in silhouette. |
| 83–98 | Release into a side view. The arms recoil and press forward again. | The first pressure front and cannon transient share index 83. |
| 99–109 | Ride alongside the leading edge toward the amber seal. | Leave enough lead distance to see the target and the beam approaching it. |
| 110–127 | Cut across the strike. Stone pieces split and rotate away under gravity. | Keep the explosion fixed at the strike location. |
| 128–148 | Pull out to the entire span for a second surge. | Read the full distance, from the fighter's hands to the debris cloud. |
| 149–179 | Settle behind the fighter as the pressure waves die away. | Leave time for airborne chips, fabric and the stereo decay. |

## Inspect the effects

Open **Detail layers** in the Outliner or follow [the layer guide](layers.md). The two bright ground pulses have separate origins. Plant samples the right sole once. Backlash radiates from the center of the seal. Gather and Compression track the two-hand charge, with a gap for the eye shot. Break adds warm arcs at the target. Wake follows the first beam tip. Return sends a faster second disturbance across the water. Crown and Foam launch two circular splashes at the far end. These nine Blender layers are independent of the shared effects tracks.

For a quiet review of the frame composition, compare indices 49, 75, 93, 115 and 144 with and without the detail layers. The energy uses a moving noise field. The sea uses a shallow animated bump. Set `flow` to false and `ripples` to zero in a copy of the take to remove those two shader effects.

## Apply the mechanics to another take

For a paired grip, put `grips` in each relevant actor key. Both ends of an interpolated interval need the entry. Targets are local to the shoulder midpoint, expressed in the torso axes in studs. For example, `"grips":{"Right":[0.66,0.22,-1.48],"Left":[-0.66,0.22,-1.48]}` braces the hands forward. R15 solves a two-link arm with the wrist aligned. R6 rotates a single rigid arm. Keep the goal inside the arm's reach and use `r6grips` to adjust its projected direction. Leave out a side to key that arm directly. Use `feet` or `r6stance` to resist the recoil.

```json
{
  "kind":"beam","actor":"Reef","sockets":["LeftGrip","RightGrip"],
  "f":25,"fire":83,"hit":110,"boost":128,"stop":148,"end":169,
  "to":[0,4.4,-32],"scale":1,"focus":[54,67],"wind":true,"gate":true
}
```

- Supply an existing actor ID. The temporal order is charge, fire, hit, boost, stop, end. Set `to` in world coordinates. The player places a reused move relative to the character's initial placement. `gate` builds a cinematic breakable target and excludes that prop from the gameplay move. `wind` adds a pair of scarf strips, rising rubble and falling embers. Leave it off for costumes without a scarf. `focus` is an optional close-up interval that adds eye glints on this face design.
- Each reference includes LeftGrip, RightGrip, LeftPalm, RightPalm, LeftSole, RightSole, Chest and Gaze. The Blender rig uses `Actor.Socket.Name`. Socket data in the matching JSON is a part name and a local offset from the part center. In Blender the charge group inherits a live midpoint from two Copy Location constraints. Move either arm to check it. The outgoing beam, travel paths, shock waves and destruction are sampled. Rebuild after editing large pose or timing changes to keep the outgoing paths and Studio synchronized.
- The mix uses 29 separate stereo cues, including the first wake, the splash and the final wash. Reuse the same timing principle for other attacks. Hold back the loudest layer until release. Give the moving front a distinct pass, then separate the low collision, brittle fracture and long decay. The Studio script plays mapped sound assets. The studio package includes instructions for using one approved mix ID or individual cue IDs.
- Studio approximates the luminous geometry with neon parts, curved segments, local lights and temporary color correction. The Blender procedural sky, material gradients, film glow and camera-relative streaks are specific to the rendered version. Inspect Studio on the intended device, especially if many copies of the move will play at the same time.
