# Two-handed beam mechanics

For a keyed face, simulated streamers, a traveling energy front or waves timed to the actual beam, see [Resonance](resonance.md). Turn off `wind` when replacing the two built-in strips with simulated cloth.

For a paired grip, put `grips` in each relevant actor key. Both ends of an interpolated interval need the entry. Targets are local to the shoulder midpoint, expressed in the torso axes in studs. For example, `"grips":{"Right":[0.66,0.22,-1.48],"Left":[-0.66,0.22,-1.48]}` braces the hands forward. R15 solves a two-link arm with the wrist aligned. R6 rotates a single rigid arm. Keep the goal inside the arm's reach and use `r6grips` to adjust its projected direction. Leave out a side to key that arm directly. Use `feet` or `r6stance` to resist the recoil.

```json
{
  "kind":"beam","actor":"Lead","sockets":["LeftGrip","RightGrip"],
  "f":25,"fire":83,"hit":110,"boost":128,"stop":148,"end":169,
  "to":[0,4.4,-32],"scale":1,"focus":[54,67],"wind":true,"gate":true
}
```

- Supply an existing actor ID. The temporal order is charge, fire, hit, boost, stop, end. Set `to` in world coordinates. The player places a reused move relative to the character's initial placement. `gate` builds a cinematic breakable target and excludes that prop from the gameplay move. `wind` adds a pair of scarf strips, rising rubble and falling embers. Leave it off for costumes without a scarf. `focus` is an optional close-up interval that adds eye glints on this face design.
- Each reference includes LeftGrip, RightGrip, LeftPalm, RightPalm, LeftSole, RightSole, Chest and Gaze. The Blender rig uses `Actor.Socket.Name`. Socket data in the matching JSON is a part name and a local offset from the part center. In Blender the charge group inherits a live midpoint from two Copy Location constraints. Move either arm to check it. The outgoing beam, travel paths, shock waves and destruction are sampled. Rebuild after editing large pose or timing changes to keep the outgoing paths and Studio synchronized.
- Hold back the loudest layer until release. Give the moving front a distinct pass, then separate the low collision, brittle fracture and long decay. The Studio script plays mapped sound assets. The studio package includes instructions for using one approved mix ID or individual cue IDs.
- Studio approximates the luminous geometry with neon parts, curved segments, local lights and temporary color correction. The Blender procedural sky, material gradients, film glow and camera-relative streaks are specific to the rendered version. Inspect Studio on the intended device, especially if many copies of the move will play at the same time.
