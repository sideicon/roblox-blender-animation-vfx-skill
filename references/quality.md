# Detail and performance

Start by asking how much detail the user wants. Offer a single number or three independent choices for motion, VFX and SFX. Recommend **3 Cinematic** when an original take is left to you. For a close reference match, preserve the reference timing and disable procedural motion until the silhouette pass agrees. Offer **4 Showcase** when they ask for the biggest treatment. Ask about performance only when it affects the delivery.

| Tier | Motion | Effects | Sound |
| --- | --- | --- | --- |
| 1 · Core | Authored poses, original easing, contacts and holds | Charge core, short path, primary hit and a few directional fragments | Main charge, steps, hit or release |
| 2 · Action | Lead with the gaze and chest, delay the wrist, add breakdowns | An orbit, shock ring, denser sparks, trail edges, selected beam spirals | Movement, air pressure, snap, release and tail |
| 3 · Cinematic | Shape the arcs, counter-rotate, add in-betweens and layered idle changes | Full shared tracks plus authored lightning, socket ribbons, fracture lines, wave crests and impact grades | Full authored stems including cloth, environment, impact fragments and recovery |
| 4 · Showcase | Stronger overlap, spring-like recovery, wrist detail and extra authored keys | Counter-rotating charge crescents, orbiting sparks, tapered rays, discharge arcs, moving pressure rings, denser meshes and screen-edge lines | Timed suction, low impact, reflected crack, stereo scatter, static, scuffs and decay |

For [combat](combat.md), Showcase also supports velocity-sensitive blade filaments, tangent sparks, a floor shock and fractures on heavy slams, translucent dodge echoes and movement-timed Foley. Use the generated sequence as a cue sheet. Apply layers to the relevant beats only.

Design for the actual shot. A walk needs weight transfer and shoes meeting ground. A blade needs a clean silhouette, impact and drag. Add wind, dust, water displacement or reflected light only where a surface or action supports it. Give the audience a quieter beat before the peak. Use negative space and complementary edge colors to separate the motion from the set. Check the line from hand to target on the brightest frame. Skip a layer that hides the eyes or contact. A tier does not generate missing choreography, source props or a location.

## Build

Run from the skill directory, writing to new project folders.

```text
python scripts/build.py take.json punch --tier 4 --optimize auto
python scripts/build.py take.json beam --tier 4 --animation-tier 3 --sfx-tier 2 --optimize mobile
python scripts/build.py punch/source.json quiet --tier 2 --secondary off --soft-cuts
python scripts/check.py punch
```

- Use `--animation-tier`, `--vfx-tier` and `--sfx-tier` independently. Precedence is per-channel flag, global `--tier`, per-channel JSON, then global JSON. A take can specify `"detail": 3` or `"detail": {"tier": 3, "vfx": 4, "sfx": 2}`. Unspecified legacy takes retain their authored action and layers with no automatic motion.
- Save a single master take. Use `"minTier": 2`, `3` or `4` on optional actor keys, FX events, Blender layers or sound cues. Keep frame 0, cut boundaries, contact and hold keys, markers and release timing in every version. Track numbers refer to the original FX list. Layers attached to excluded events drop out. Anchor tracks for active layers stay alive.
- For creative control, write important Foley cues explicitly. Tag the primary whoosh `"minTier": 1` if it is the key sound. Imported WAV cues stay dry. Add `"dry": true` to a designed cue to skip automatic sweeteners. No music or voices are added. Sparse takes can receive supporting layers starting at tier 2. Silent takes stay silent.
- `--blocking` is silent and drops effects and Studio. `--soft-cuts` removes the impact grade and camera streaks. It leaves the original luminous geometry and moving lights. `--no-layers` omits Blender mesh passes.
- `source.json` is the master for changing tiers. Reapply your build flags. `take.json` is the resolved version used for verification. Rebuilding it without detail overrides avoids adding effects twice. Keep local source files private.

## Compare the choices

Render each of four builds of the same source to its `frames` directory with the same settings. Supply them in numerical order.

```text
python scripts/reel.py t1 t2 t3 t4 comparison.mp4
```

The reel plays each mix and then shows the four takes together with the Showcase mix. Counts depend on the take.

## Optimization

Choose a profile independently from the artistic tier. Preserve camera samples, actor poses, markers, grips, audio and hit timing across performance versions. Render the busiest frame both ways. Compare the core, aim, readable travel and contact before accepting the reduced load.

| Profile | Build | Client |
| --- | --- | --- |
| `full` | Keep all selected artwork | Draw all included tracks |
| `balanced` | Reduce secondary tracks, particles, mesh density and screen lines | Fewer segments per curve and reduced FX shadows |
| `mobile` | Keep essential tracks and sparse representative details, reduce mesh density and skip water ripple shading | Coarser complete curves, no FX point lights or FX shadows |
| `auto` | Keep the full artwork and timeline | Adjust by recent frame cadence and move distance |

Use `--optimize` alone for balanced, or add a profile explicitly. JSON accepts `"optimize": "mobile"`. Default is full. Auto is a playback option for Studio. For a smaller download choose a reduced build. No runtime control can recover tracks removed during export.

Use the shortest history that still shows a turn. The native guard-to-tip Trail reuses its attachments across strokes. Its lifetime scales with the playback budget. Keep translucent layers separated in depth and avoid covering the screen with haze. Check overlapping bright trails and pressure rings on the target device. See [Roblox's guidance on rendering and overdraw](https://create.roblox.com/docs/performance-optimization/improve).

Open `budget.json` for the available playback profiles. `nativeTrailWindows` counts authored blade windows separately. Native Trails, retained attachments and base scene geometry are outside the active FX part counts. `sharedTracks` counts exported FX tracks. `transformKeys` counts their sampled transforms. `studioFXParts` totals the parts across track lifetimes at a fixed setting. `peakActiveFXParts` counts the largest simultaneous allocation including each curve's hidden driver. This excludes avatar, props, set dressing, lighting, audio and Blender-only meshes. These figures are estimates from the timeline. Benchmark frame time, memory, concurrent moves and thermal behavior on the target device before promising a frame rate.

The client creates tracks when needed and releases them when they finish or fall outside the budget. It only records the short joint histories used by trails. Auto reduces a level when the measured rate over at least 0.28 seconds drops below 29 updates per second. It raises one after sustained recovery above 49 for at least 1.1 seconds. Moves beyond 65 and 125 studs are capped at balanced and mobile respectively. These are heuristics. For a predictable result use a fixed profile.

```lua
local clip = require(script.Parent.ClipAnimation.Player)
clip.SetQuality("mobile") -- set from a local preference or settings button
local stop = clip.PlayMove(character, {fadeIn = 0.12})
clip.SetQuality("auto") -- applies to active and future playback
stop()
clip.SetQuality(nil) -- reset to the export default
clip.PlayCutscene({quality = "balanced"}) -- private override for this call
```

For an existing client menu, call `local unbind = clip.BindQualityButton(button)` with a TextButton and omit the per-call override. The button cycles through automatic and available fixed settings. Call `unbind()` before removing it. No new UI is inserted by default.

Keep quality decisions local. Do not tie damage, invulnerability, scoring or server authority to a visible particle, playback callback or client quality.
