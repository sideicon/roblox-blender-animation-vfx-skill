# Impact direction · v0.4 preview

Use this pass to connect a keyed performance to partner reactions, camera movement, material sounds and visible damage. Work in the editable source take. Frame indices start at zero and include both ends. Blender, rendered filenames and the replay counter start at one. Distances use studs, with Y up.

## Plan the action

1. Give each weapon a distinct approach, recovery time and line of attack. Key the footwork, the opposing guard and the exit. Establish reach in a wide view before a tight catch. Follow [combat](combat.md), [motion polish](polish.md) and [blade and shield setup](showcase.md).
2. Build a silent blocking pass. Measure contacts before adding reactions. Use the actual `role: "weapon"` and `role: "shield"` props. Record intended windows in `expectedContacts` so the build can reject unwanted hits elsewhere. Oriented boxes are an approximation at the sampled frames. Check fast, narrow weapons between frames as well.
3. Add `exchanges`. Choose the probe that leads the motion, the character responding, and the material struck. The build samples their motion once for Blender and Studio. It bakes reactions into the animation. Live opponents still need game logic.
4. Frame the approach, impact and exit. Preserve screen direction across the cut. Use `camera: 0` when matching a filmed camera. With an original camera, start near 0.4, use a higher angle if the shield is edge-on, then release to a wide shot. Keep the eyes and silhouette legible under the brightest layer.
5. Compare `contacts.json`, `direction.json`, `budget.json` and the rendered frames. Adjust base poses if reactions are repeatedly reduced. Check the scene again after changing the rig, animation tier, polish settings or camera.

## A small test

Copy `assets/template.json` into a working folder. Merge the following top-level fields into the copy. This is a timing and materials test with the template's stationary Lead. For a finished shot, animate the body that drives the impact.

```json
{
  "detail": 4,
  "exchanges": [
    {"id":"Land","actor":"Lead","kind":"ground","material":"stone",
     "probe":"RightSole","f":6,"weight":1.2,"camera":0.45,"shards":12}
  ],
  "breakables": [
    {"event":"Land","p":[2,0.6,1],"size":[1,1.2,0.6],"split":[2,2,1],"waveSpeed":25}
  ],
  "layers": [
    {"id":"Floor","kind":"rupture","event":"Land","f":6,"end":23,
     "radius":2,"count":12,"gain":[[6,0.4],[9,1],[23,0.1]]},
    {"id":"Wind","kind":"pressure","event":"Land","f":6,"end":15,
     "radius":1.8,"count":16,"gain":[[6,1],[15,0]]},
    {"id":"Wheel","kind":"dial","actor":"Lead","part":"LeftHand","f":1,"end":17,
     "offset":[0,0,-0.4],"r6offset":[0,-0.78,-0.4],"radius":0.7,"spin":5,
     "gain":[[1,0],[6,1],[17,0]]}
  ]
}
```

For a pair with a measured shield catch at 38–41 and a clear dodge at 64–68, use these example entries. Substitute actual IDs, verified frames and probe names.

```json
[
  {"id":"Catch","f":38,"end":41,"actor":"Pike","target":"Guard","probe":"tip",
   "kind":"shield","reaction":"brace","material":"ward","weight":1.4,"camera":0.55},
  {"id":"Pass","f":64,"end":68,"actor":"Pike","target":"Guard","probe":"tip",
   "kind":"evade","reaction":"duck","side":-1,"lead":9,"tail":8,"shake":0,"camera":0.25}
]
```

## Choose the response

| Control | Behavior |
| --- | --- |
| `id`, `actor`, `f`, optional `end` | Use unique IDs starting with a letter, up to 21 letters, digits or underscores. Use a separate ID for each contact or miss. |
| `kind`, `target` | `blade`, `shield` and `body` require a measured hit each frame. `evade` requires clear separation. All four require another actor. For a shield bash, set `weaponOwner` to the actor whose weapon touches the shield. |
| `ground` or `pulse` | These kinds use the chosen probe or a world-space `point`. Ground projects to `floor` (default 0). Time them manually. They do not assert a collision. |
| `probe`, `weight` | Use an actor probe or a standard socket such as `RightGrip` (default), `RightSole` or `LeftPalm`. Peak approach speed over roughly 0.18 seconds and weight (0.1–3) drive force. Choose the moving contact end of the tool. |
| `reaction` | Choose `brace`, `counter`, `duck`, `slip`, `vault`, `recoil` or `off` (default). Active reactions need a target. R15 adds upper body rotation and gaze. R6 uses head motion to preserve its rigid stance. Author jumps, steps and changes of footing explicitly. |
| `response`, `side`, `lead`, `tail` | Scale by 0–2. Choose −1 or 1, or infer the side from approach. Lead and tail are positive frame counts, default 8 and 11. Allow recovery space between beats. |
| `camera`, `shake` | Each accepts 0–2. Camera defaults to 0. Enable to pan, move in and narrow the vertical field of view around the contact. Shake defaults to 1 and decays from contact. Set it to 0 for evasions or a steadier cut. Preload and recovery stop at adjacent cuts. |
| `material`, `sound`, `db` | `steel`, `ward`, `stone` or `glass`. The sound follows screen position, weight and the SFX tier. A miss receives air only at tier 2 or higher. Use `sound: false` to supply your own cues, or adjust the starting gain (default −8 dB). Avoid doubled transients. |
| `power`, `shards`, `colors` | Scale the shared hit from 0–3, choose 0–96 fragments, override core, body and edge with three six-digit hex strings. Separately authored layers and breakables have their own controls. |

The pass protects measured contact frames and reduces a whole reaction when it introduces another weapon hit. Inspect `responseScale`, `rejectedContacts`, peak angles and the projected path in `direction.json`. A zero scale leaves the keyed response in place. Check overlaps between layered reactions visually. For exact silhouette work, start with `reaction: "off"` and compare the final matte again after enabling it.

## Keep the effect attached

- **Dial** follows the local part, offset and optional Euler rotation `r`. Supply degrees per frame with `spin`. Use `world: true` for a level ring that translates with the limb. Check hand offsets independently on R6.
- **Pressure** follows the measured point through the lock, then releases at its last position. Its plane faces the camera at first contact. **Rupture** stays on the floor at the first point. Both begin on the linked exchange frame. Extend `end` long enough for the plates to settle. Give layers at least two samples, a positive radius, and 1–128 elements. A custom `palette` uses three color and emission pairs for dial or pressure, four for rupture.
- **Breakables** replace the corresponding scenery. Avoid a second solid copy underneath. Each box uses `p`, `size`, optional `r`, `color`, `glow`, `floor` and `force`, and a three-axis `split` with at most 72 pieces. Each piece moves when the wave reaches its center at `waveSpeed` studs per second. The baked bounce uses a horizontal floor. Cutscene props do not modify a live map or follow a reusable move.
- Studio uses shared lights, rings, sparks, fragments, moving scenery and a simplified dial. The fine mesh passes are Blender detail. Keep the split small because every scenery piece persists even on mobile. Compare `--optimize mobile` with `auto` and measure device performance separately. Supply approved Studio audio IDs.

## Review and delivery

Run from the skill folder using the environment in [build](build.md). Choose fresh output directories.

```sh
python scripts/build.py source.json Project
python scripts/check.py Project
python scripts/board.py Project --plan
```

Pass the printed indices to `python scripts/render.py Project --folder proof --frames` for a fast review, then use `python scripts/board.py Project Shots --frames Project/proof`. Repeat the plan with `--exchanges` for every angle of a hold. The board checks a six-percent edge margin on projected exchange centers. It cannot detect occlusion. Review faces, fast transitions and the shot on both sides of each cut.

```sh
python scripts/render.py Project
python scripts/board.py Project ExchangeViews --exchanges
python scripts/media.py encode Project --before-video original.mp4 --embed-replay
python scripts/media.py compare original.mp4 Project comparison.mp4 --before
```

Only include a previous film the user wants shared. Use matching duration, frame rate, edit timing and starting frame. An embedded replay contains both movies and both soundtracks. The comparison MP4 uses the new mix. For a separate movie path pass `--video` to the comparison command. Omit `--before-video` for a standalone remake.

In the replay, freeze an exchange, press **A** to switch versions, and use the arrow keys to step. **B** shows the new paths. Click an individual label to isolate a weapon or shield. The chapter notes, markers and speeds refer to the new take. Recheck sync after any retime. Keep the user’s clips and finished projects outside the skill and installers.
