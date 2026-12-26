---
name: roblox-blender
description: Adapt an uploaded anime or action clip into a Roblox-style 3D animation in Blender, or animate an original move. Use for R15 and R6 rig references, cinematics, fights, two-hand beams, attached lightning, motion trails, water effects, layered Foley, and Roblox Studio cutscenes or moves.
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
- Default to **R15**. Mention **R6** as an option without making the person answer an extra question. Default to an editable Blender project and video plus a Studio cutscene and a reusable move for each actor. For Blender-only requests, use `--blender-only` to keep the complete render, effects and sound. Skip Studio work when it is out of scope.
- If the reference is missing, ask for the upload or an accessible local path and the intended section if ambiguous. A title alone cannot establish frame-accurate action. For an original brief, start from the described movement.

## Choose the model

Check the [model sheet](assets/rigs/comparison.png) for silhouette, reach and joint count. The builder appends the selected Blender rig and reads the matching dimensions and sockets from its JSON. Use the GLBs to inspect the same neutral models in other 3D tools. Both are original block rigs. For a supplied avatar compare the actual rest axes, joint offsets and proportions before retargeting.

| Rig | Blender | Portable model | Pivots and sockets |
|---|---|---|---|
| R15, default | [R15.blend](assets/rigs/R15.blend) | [R15.glb](assets/rigs/R15.glb) | [R15.json](assets/rigs/R15.json) |
| R6 | [R6.blend](assets/rigs/R6.blend) | [R6.glb](assets/rigs/R6.glb) | [R6.json](assets/rigs/R6.json) |

For a two-handed charge, sustained beam, target break or impact cut, see [Tidebreak](references/tidebreak.md). For a quick one-hand strike see [Breakwater](assets/pulse.json).

## Read the clip before posing

Follow [the build guide](references/build.md) to inspect the file and its timing. Watch the clip when possible and open the contact sheets. Inspect dense frames around fast action and cuts. Preserve the clip's framing, cadence, poses, timing, relative scale, camera movement and cuts as closely as the rig allows. Use uploaded material for source-specific subjects and staging. Keep original briefs original.

Make a small shot ledger in the project with source seconds, output frame ranges, actor and prop positions, camera/lens, anticipation, contact, hold, recovery, effect anchors and sound onsets. Mark hidden details as inferred. Keep screen direction and handedness consistent through cuts. Distinguish a moving camera from a character crossing the set by tracking background landmarks. Work in source time, mapping each timestamp once with `round((pts - in_point) * fps)`.

## Animate and review

1. Author a project-specific take using [the timeline guide](references/timeline.md). Use the examples to learn the format, test the setup or reproduce a requested demo. For new work, design the poses, stage, effects, camera and sounds around the actual brief. When a requested effect, prop, deformation or rig exceeds the helper, extend a project-local copy or animate it directly in Blender and update any requested Studio counterpart.
2. Block in 3D at real depth. Set contacts and camera first, then the lead-in, follow-through and settling poses. Compare silhouettes, eyelines, hand paths, foot plants and negative space at matching frames. Adjust the hips and staging for shorter limbs. Preserve holds, impact frames and intentional stepped timing. Use genuine 3D motion between views.
3. Render a low-resolution pass. For rough review, deliver the silent blocking video and wait for feedback. For per-shot review, show the current shot with its time range and wait before advancing. For single-pass work, review and fix the blocking yourself.
4. Apply [effects and sound](references/timeline.md#effects-and-sound) after the motion reads clearly. Use [Blender detail layers](references/layers.md) for socket trails, lightning, energy surfaces, ground fractures and water reactions. Decide what each effect communicates. Protect the eyes, hands and contact point through camera changes. Compare the busiest beats with those layers muted and remove distractions. Default to fresh layered SFX only, without voices or music. Match movement, contact and decay. Keep the original clip soundtrack out of the mix unless the user asks to use it.
5. Render, encode, reopen and check [each requested output](references/build.md#delivery-checks). For a close match, compare the local source and render in sync with `media.py compare`. Share the video and editable project with its audio. Include Studio files when requested or part of the agreed delivery. Tell the user which rig, review mode and look were used, where any close match was constrained, and what was actually tested. Distinguish local file checks from a Studio Play test. Do not publish assets or change a live experience as part of a local export.
