---
name: roblox-blender
description: Create and review Roblox R15 and R6 animations in Blender from an uploaded clip or an original brief. Use for silhouette matching, weight-aware combat, secondary motion, weapons, shields, beams, projectile volleys, layered VFX and sound, four detail tiers, camera direction, 3D orbit and before-and-after replays, GIFs, optimization, and Roblox Studio cutscenes or moves.
---

# Roblox animation in Blender

Act as the animator. Inspect the supplied footage, author the performance, render and check the result, and deliver the files. The scripts build what you key. They do not infer choreography from pixels.

## Check the workspace

Use this folder's scripts and reference files from Codex, Claude Code or a compatible skill host. Resolve paths from this `SKILL.md`. Keep source clips, private assets and generated projects in a separate working folder. Never publish user material as part of a demo.

Check access to the footage, Blender or `bpy`, and FFmpeg before promising a render. When the host cannot read a video, use available frames or ask for key frames and timestamps. If the host cannot run Blender, still produce the shot ledger, an editable `take.json` when the brief is sufficient, and the exact local build commands. Identify any untested output. Never describe a plan as a rendered movie.

## Agree on the take

Use choices the person already gave. Ask the missing creative choices together, in plain language, before committing to the look.

- **Look** — offer blocky avatars with outfits and a set matched to the clip, plain dummies on a simple stage, or their own avatars and map. For the last option, obtain the relevant files or a usable export. Preserve their rig and map.
- **Review** — offer a finished result in one pass, a rough animation for approval before effects and sound, or approval after each shot. Respect the selected stopping points. If asked to decide, pick the clip-matched look and a single complete pass.
- **Detail** — offer **1 Core** for the main beats, **2 Action** for stronger motion and trails, **3 Cinematic** for layered animation, lighting and Foley, or **4 Showcase** for the fullest treatment. Let one number cover all three channels or accept separate animation, VFX and SFX tiers. Follow [detail and performance](references/quality.md). When asked to decide, use 3. Keep plate timing and contact poses at every tier.
- **Performance** — offer optional optimization independently. Use balanced when someone just asks to optimize, mobile for a lean export and auto for player-side adaptation. Show how to change the client preference. Retain an editable full master and compare the heaviest frame. Report measured counts separately from actual frame-rate tests.
- Default to **R15**. Mention **R6** as an option without making the person answer an extra question. Default to an editable Blender project and video plus a Studio cutscene and a reusable move for each actor. For Blender-only requests, use `--blender-only` to keep the complete render, effects and sound. Skip Studio work when it is out of scope.
- If the reference is missing, ask for the upload or an accessible local path and the intended section if ambiguous. A title alone cannot establish frame-accurate action. For an original brief, start from the described movement.

## Choose the model

Check the [model sheet](assets/rigs/comparison.png) for silhouette, reach and joint count. The builder appends the selected Blender rig and reads the matching dimensions and sockets from its JSON. Use the GLBs to inspect the same neutral models in other 3D tools. Both are original block rigs. For a supplied avatar compare the actual rest axes, joint offsets and proportions before retargeting.

| Rig | Blender | Portable model | Pivots and sockets |
|---|---|---|---|
| R15, default | [R15.blend](assets/rigs/R15.blend) | [R15.glb](assets/rigs/R15.glb) | [R15.json](assets/rigs/R15.json) |
| R6 | [R6.blend](assets/rigs/R6.blend) | [R6.glb](assets/rigs/R6.glb) | [R6.json](assets/rigs/R6.json) |

For two-handed charges and target breaks, see [beam mechanics](references/beam.md). Start new takes from [the neutral template](assets/template.json).

## Read the clip before posing

Follow [the build guide](references/build.md) to inspect the file and its timing. Watch the clip when possible and open the contact sheets. Inspect dense frames around fast action and cuts. Preserve the clip's framing, cadence, poses, timing, relative scale, camera movement and cuts as closely as the rig allows. Use uploaded material for source-specific subjects and staging. Keep original briefs original.

Make a small shot ledger in the project with source seconds, output frame ranges, actor and prop positions, camera/lens, anticipation, contact, hold, recovery, effect anchors and sound onsets. Mark hidden details as inferred. Keep screen direction and handedness consistent through cuts. Distinguish a moving camera from a character crossing the set by tracking background landmarks. Work in source time, mapping each timestamp once with `round((pts - in_point) * fps)`.

## Specialized workflows

- **Replay in 3D** — deliver [3D orbit](references/orbit.md) with new interactive replays by default. Add named focus points for remote targets. Scrub a contact, press **O**, rotate around it and toggle the stage and effects to check the grip, silhouette and clearance. Return to the film to judge framing. Inspect `sightlines` and the `board.py --impacts` sheets for obscured hits. Explain any limitation if only the movie is available.

- **Staggered attacks** — use [volleys](references/volley.md) for summoned blades, shards or orbs. Pose the attacker first. Stage the reveal, release and arrival as separate beats. Give each projectile a readable path to the target’s position at its own hit. Verify the last impact before a brief pause and the finisher. For a reusable move, mark all held weapon and shield pieces with their roles and check that the assembled prop follows the grip.

- **Strikes and hit stops** — use [Kinetic](references/kinetic.md) for a punch, kick or weapon that launches a pulse or projected fist. Set the launch point and check the hand or foot path before adding a hold. Watch the face and leading edge at full speed. Scrub the speed and travel curves, then press **W** on a paired replay to compare the same frame.

- **Expressions, cloth and energy** — use [Resonance](references/resonance.md) for a gaze shift or blink, trailing cloth, a traveling surge or water reacting to a beam. Time the face to the decision and let loose fabric follow the body. Inspect the pin, grip and target errors in `performance.json`, then scrub the curves in the replay. For smaller Studio files, try `compactStudio` and verify every decoded key.

- **Reactive combat and camera direction** — use [the impact guide](references/direction.md) for coordinated reactions, material sounds, breakable props, attached effects and shot boards. Author the attack, footwork and intended contacts first. Check `direction.json` for weakened reactions and off-screen hits. Keep the reference camera locked when matching a clip. For a remake, preserve the original timing, offer a frame-matched comparison and use `--before-video` in the replay when the earlier movie is available for sharing.

- **Motion polish** — for planted R15 steps, changing loads or a two-handed grip, use [motion polish](references/polish.md). Set foot contacts, protect impact timing, solve the stance and check the world-space results in `motion-report.json`. Review toe roll, reach and support during recovery. Use the R6 rigid stance when appropriate.
- **Silhouette changes** — use `shadow.py --motion-map` on matching cuts for a close remake. Mask foreground occluders, check the most changed frames and remeasure after edits. Distinguish deliberate changes in motion from misses at protected contacts.

- **Fights and replays** — follow [the showcase guide](references/showcase.md). Establish which hand drives each weapon. Set the contact frames and keep near misses clear. Inspect `contacts.json` before adding sparks and sound. Anchor the full cutting edge at both ends. Watch the replay at quarter speed, step through each catch and verify the recovery from the next camera too.

- **Weapons, dodges and loads** — use [combat and load studies](references/combat.md) for an original combo or when weight changes the performance. Compare timing, balance, floor clearance and recovery with effects muted. Treat generated keys as editable starting points. Keep reference timing authoritative.
- **Shadow copy** — for close footage matches, use [silhouette review](references/shadow.md) before final effects. Compare the actual source and the Blender actor at matched times. Isolate weapons and props separately. Measure contours and directed grip-to-tip motion. Fit observed points only on a free limb and check the result from multiple views. Inspect worst frames, correct the camera and motion, then repeat. Keep automatic offsets off during alignment. Distinguish visible mask agreement from inferred motion.
- **Motion** — for idles, transitions, locomotion, attacks or follow-through, use [secondary motion](references/motion.md). Author the primary action first. Keep pins on contacts, grip and foot constraints, and preserve holds. Check cyclic motion across its seam. For clips use secondary motion only where supported by the footage.
- **Tier comparisons** — if requested, render the same take at all four levels and use `scripts/reel.py` to audition the sounds separately and compare frames in sync.

## Animate and review

1. Author a project-specific take using [the timeline guide](references/timeline.md). Use the examples to learn the format, test the setup or reproduce a requested demo. For new work, design the poses, stage, effects, camera and sounds around the actual brief. When a requested effect, prop, deformation or rig exceeds the helper, extend a project-local copy or animate it directly in Blender and update any requested Studio counterpart.
2. Block in 3D at real depth. Set contacts and camera first, then the lead-in, follow-through and settling poses. Compare silhouettes, eyelines, hand paths, foot plants and negative space at matching frames. Adjust the hips and staging for shorter limbs. Preserve holds, impact frames and intentional stepped timing. Use genuine 3D motion between views.
3. Render a low-resolution pass. For rough review, deliver the silent blocking video and wait for feedback. For per-shot review, show the current shot with its time range and wait before advancing. For single-pass work, review and fix the blocking yourself.
4. Apply [effects and sound](references/timeline.md#effects-and-sound) after the motion reads clearly. Use [Blender detail layers](references/layers.md) for socket trails, lightning, energy surfaces, ground fractures and water reactions. Decide what each effect communicates. Protect the eyes, hands and contact point through camera changes. Compare the busiest beats with those layers muted and remove distractions. Default to fresh layered SFX only, without voices or music. Match movement, contact and decay. Keep the original clip soundtrack out of the mix unless the user asks to use it.
5. Render, encode, reopen and check [each requested output](references/build.md#delivery-checks). For a close match, supplement the shadow pass with a synced `media.py compare` of the final footage. Share the video, its offline interactive replay with 3D orbit and the editable project with its audio. Keep a linked replay beside its matching MP4, or use `--embed-replay` for one portable page. For a requested showcase, export a GIF and a still from the finished render. Choose the frame where the pose and the effect read together. Include Studio files when requested or part of the agreed delivery. Tell the user which rig, review mode and look were used, where any close match was constrained, and what was actually tested. Distinguish local file checks from a Studio Play test. Do not publish assets or change a live experience as part of a local export.
