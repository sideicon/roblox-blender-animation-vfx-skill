# Build and review

Run commands from the skill directory, keeping the take and all outputs in the user's project. Use absolute project paths when necessary. The helpers target Blender 4.5 LTS with Cycles and NumPy. A separate Python 3.11 environment with `bpy==4.5.18` can also run the Blender scripts headlessly. Python media tools use Pillow and FFmpeg with H.264/AAC support. They find FFmpeg via the `FFMPEG` environment variable, PATH, or `imageio-ffmpeg`. Check for existing tools first. If needed, a private environment can be prepared with the following commands. Use its Python executable in place of `python` below.

First check for an existing private Python at `~/.cache/roblox-blender/Scripts/python.exe` on Windows or `~/.cache/roblox-blender/bin/python` elsewhere. Use it if the imports work. Otherwise create a separate environment if necessary. For example, in PowerShell run the following in a fresh location.

```powershell
py -3.11 -m venv "$HOME/.cache/roblox-blender"
$python = "$HOME/.cache/roblox-blender/Scripts/python.exe"
& $python -m pip install "Pillow>=10.1" imageio-ffmpeg "numpy==1.26.4"
& $python -m pip install bpy==4.5.18
```

The last line is only for a headless Python environment without a Blender executable. In Blender CLI mode, launch **a fresh process** for each build or render. The builder resets the background scene. Use separate output folders for revisions. Scripts accept paths with spaces when quoted.

For [tier selection and optimization](quality.md), [shadow copies](shadow.md) or [secondary motion](motion.md) follow the dedicated workflow. The comparison and move tools run in ordinary Python. The matte renderer requires Blender or `bpy`.

## Source timing

```text
python scripts/media.py inspect reference.mp4 review --step 4 --width 640
python scripts/media.py inspect reference.mp4 contact --start 0.70 --end 1.35 --step 1 --width 960
```

Open `sheet_*.jpg` and individual `src_*.jpg`. The sheet frame labels are zero-based within the trimmed section. Filenames number the sampled images. `timing.json` records the actual seconds from the first video frame, dimensions, a frame-rate hint, presentation timestamps for the entire interval and a rough change score for each sampled pair. Camera cuts, flashes and rapid moves can all create peaks. For variable frame rates, use the timestamps. Use `--step 1` for short clips or dense analysis. Work in sections on long footage to limit disk use.

## Build, render and encode

```text
python scripts/build.py take.json rough --blocking
python scripts/render.py rough --width 640 --samples 3
python scripts/media.py encode rough
python scripts/build.py take.json final
python scripts/check.py final
python scripts/render.py final --frames 0 5 9 --folder checks --width 640 --samples 4
python scripts/render.py final --samples 24
python scripts/media.py encode final
```

For a Blender executable replace the commands targeting Blender as follows. Keep the media commands in ordinary Python.

```text
blender -b --factory-startup --python-exit-code 1 -P scripts/build.py -- take.json final
blender -b --factory-startup --python-exit-code 1 -P scripts/check.py -- final
blender -b --factory-startup --python-exit-code 1 -P scripts/render.py -- final --samples 24
```

- Use `assets/template.json` to verify the neutral rig. Add `--rig R6` to the build command to use the six-part variant. `--blocking` omits effects, sound and Studio packaging.
- Each actor uses the matching model in `assets/rigs`. For a rig redesign, change the matching layout JSON in a working copy and run `scripts/rigs.py` with Blender in the background. This replaces both pairs of model files in that copy. Check the GLBs after reimport by lifting one limb and inspecting its opposite and the attached socket. Recheck limb lengths, leg and arm solvers when proportions change.
- Run `scripts/check.py` on a fresh helper-generated build. It reopens the Blender project, compares samples, visibility and audio placement, and checks the Studio XML if present. Changes made directly in Blender will understandably differ. Review intentional edits in context.
- Render test frames inside the actual frame range. Add `--optix` on supported NVIDIA devices. Use `--cull` to hide inactive FX geometry during the render. Run one GPU render at a time on devices with limited VRAM. Omit it for CPU. `--resume` skips files already present, so only use it for an interrupted render with identical settings. Keep low-res test frames separate. The encoder expects a complete consecutive PNG sequence.
- Use `--width` for previews. Omit it for the take's intended resolution. Use matching aspect ratios. Preserve fractional frame rates such as 23.976 where applicable. Allow disk space for all PNGs. A long project may need per-shot builds and a final assembly.
- The generated `animation.blend` is editable. The timeline is the common input to both builds. To carry changes across platforms, revise the take and regenerate, or sample the edited Blender armature into the rig's rest basis and rebuild the corresponding Studio data. Changing the Blender file alone will leave the previous Studio export untouched. The encoder reads `audio/mix.wav`. After editing the Blender sequencer, render a new matching mix before encoding.
- For supplied rigs, inspect a copy with script execution disabled. Map controls against the real joint hierarchy and rest axes, key the actual rig, then bake evaluated transforms. Use the exact target rig in Studio for retargeting tests. Custom assets require project-specific import and alignment. The helper's built-in rigs are block approximations.

## Blender-only production and review

Run these commands for a complete Blender-only film. A reference is optional for an original move.

```text
python scripts/build.py take.json film --blender-only
python scripts/check.py film
python scripts/render.py film --beats --width 640 --samples 4 --folder review
python scripts/render.py film --width 1280 --samples 10
python scripts/media.py encode film
python scripts/media.py compare reference.mp4 film match.mp4 --start 1.25
```

- Use `--beats` to render the first and last frames plus one frame before, on and after each shot start and named marker, where available. Specify either `--beats` or `--frames`. Use a separate folder for these checks.
- For `compare`, set `--start` to the source in-point in seconds, or omit it for zero. It reads the project movie and take, fits the source into the output aspect, and aligns them at the take frame rate. Landscape panels stack vertically. Square or portrait panels sit side by side. The counter starts at Blender frame 1. A shorter input can shorten the comparison. Check its length and verify the final shot. Only the project supplies audio. Use `--silent` for visual review. For a revision, use an earlier film as the first argument with `--before`. If FFmpeg lacks drawtext or a font, use `--plain` with a fresh output path.
- Use `--soft-cuts` at build time to remove impact grades and camera streaks. It still includes luminous geometry and moving lights. For layer isolation and motion controls see [Blender detail layers](layers.md).
- The default build includes Studio files. Use `--blender-only` on each build for a Blender-only delivery, including when rebuilding a previously saved take. The checker uses the saved delivery settings.

## Delivery checks

1. Reopen the saved project in a new process. Check the armature, posed parts, visible stage, markers, effects and relative sound paths. Render one frame before, during and after each major contact, plus both sides of cuts. Check the encoded video using the same inspection command as the source. Compare frames at matching times. For suspicious movement, inspect every frame through the interval. Check occlusion, foot slip, clipping, unintentional spins, frozen trails and excess glare.
2. Check stream resolution, frame count, duration, audible onsets and tail. Listen when possible. In the mix, peaks should stay below full scale. Use an extra silent lead-in or tail only when the reference or user calls for it.
3. When Studio is in scope, check the `Studio` folder. Open `Preview.rbxlx` and run Play when Studio is available. Verify camera restoration, cleanup, retrigger and cancellation. Test `PlayMove` on a dummy of the same rig and check a moving hand, a released effect and the native sequence markers. If Studio is unavailable, check XML, decode the ordered Timeline chunks, inspect pose parents and validate Luau with a compatible tool if available. Report untested runtime behavior.
4. Deliver `film.mp4`, [the interactive replay](showcase.md) (`film.html`, `replay.json`, `contacts.json` and [orbit data](orbit.md) in `orbit.json` when available), `animation.blend`, `rig/`, `source.json`, `take.json`, `budget.json`, `audio/`, any `sources/`, and the shot ledger. Include `Studio/` for a Studio delivery. Keep raw reference frames, caches and temporary renders separate. The place is for preview, the model is for insertion, and the included Studio instructions explain the two playback methods. Warn when Studio audio still needs approved IDs. See [Roblox audio imports](https://create.roblox.com/docs/audio/assets), [native sequences](https://create.roblox.com/docs/reference/engine/classes/KeyframeSequence), and [joint compatibility](https://create.roblox.com/docs/reference/engine/classes/AnimationConstraint).
