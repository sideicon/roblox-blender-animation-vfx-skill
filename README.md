# Roblox Animation in Blender

> [!WARNING]
> **This is a very early beta version.** Expect rough edges, especially with custom avatars, fast cuts, and Roblox Studio playback. Work on a copy of your project and preview the motion before committing to a full render.

A Codex skill for turning a reference clip or an original move into an editable Blender animation with Roblox-style characters, moving cameras, layered visual effects, and original sound effects.

[![Tidebreak, a fighter casting a blue energy beam across a flooded causeway](assets/tidebreak.jpg)](assets/tidebreak.mp4)

**[Watch Tidebreak](https://raw.githubusercontent.com/sideicon/roblox-blender/main/assets/tidebreak.mp4)** · [Explore the shot breakdown](references/tidebreak.md) · [Compare the rigs](assets/rigs/comparison.png)

Tidebreak runs for 7.5 seconds at 24 fps. Watch the charge follow both hands and the water split beneath the beam. The video includes three brief flashes. Use `--soft-cuts` when building to omit the high-contrast impact frames and screen-edge streaks.

## Try it in Codex

1. Install the skill using the command below, or [download the ZIP](https://github.com/sideicon/roblox-blender/archive/refs/heads/main.zip) and extract its contents into a folder named `roblox-blender` inside your Codex skills directory. Check that `SKILL.md` sits directly inside that folder.
2. Restart Codex. Attach a short clip you have permission to use, or describe an original move.
3. Ask for a rough pass first. Choose **R15** for articulated elbows and knees or **R6** for rigid limbs. Use the [setup guide](references/build.md) if the rendering tools are missing.

```sh
git clone https://github.com/sideicon/roblox-blender.git "$HOME/.codex/skills/roblox-blender"
```

If you use a custom `CODEX_HOME`, install under its `skills` directory.

**Example prompt**

> $roblox-blender Use the attached clip to animate an R15 fighter. Match the cuts, poses, and camera as closely as the rig allows. Show me a silent blocking pass before adding effects. Keep the charge between the hands and leave the impact at the target. Deliver a Blender project and MP4 with original sound effects only.

The skill guides the assistant through inspecting the footage, planning shots and keying a take. The scripts turn that authored timeline into a scene. They do not extract motion capture automatically. You can also ask for a finished pass in one go or review one shot at a time.

## What you get

| Output | What's included |
| --- | --- |
| Blender scene | Editable rig, poses, camera, lights, effect collections and sound strips |
| Render and audio | MP4, stereo mix and individual WAV cues. Music and voices are off by default. |
| Take | A JSON timeline you can edit and rebuild for a different rig or timing |
| Optional Studio files | Preview place, insertable model, cutscene and reusable move |

**Studio is optional.** Use `--blender-only` to skip Studio packaging. Blender-specific shaders and detailed effects stay in Blender. The Studio player needs approved audio IDs, and live playback has not been verified in this beta.

## Build the demo yourself

For a headless build, use Python 3.11 in a fresh virtual environment. Run these commands from the repository root with the environment activated. The Blender Python package is a large download. If you already have Blender 4.5 LTS, see the [Blender command-line instructions](references/build.md) for the alternative setup.

```sh
python -m pip install -r requirements.txt
python scripts/build.py assets/tidebreak.json output/tidebreak --blender-only
python scripts/check.py output/tidebreak
python scripts/render.py output/tidebreak --width 1280 --samples 10
python scripts/media.py encode output/tidebreak
```

Open `output/tidebreak/film.mp4` or `output/tidebreak/animation.blend`. Keep the adjacent `audio` folder with the Blender file. Use a new output folder for each build.

For a smaller test, use [Breakwater](assets/pulse.json), a 60-frame punch. Add `--rig R6` to the build command to try the classic rig. Add `--beats --folder checks` to the render command for a quick look at shot changes and impact frames before rendering the complete movie.

## Customize and give feedback

- [Timeline guide](references/timeline.md) covers poses, sound cues, camera cuts and effects.
- [VFX guide](references/layers.md) covers branching lightning, trails, cracks, wakes and splashes.
- [Build and review guide](references/build.md) explains how to compare the render with your clip.

[Report a bug](https://github.com/sideicon/roblox-blender/issues/new/choose) with your rig, Blender version, steps to reproduce, and the first affected frame. A small original example helps. Remove private paths and footage you cannot share.

## License

Released under the [Apache License, Version 2.0](LICENSE). This independent project is unaffiliated with Roblox Corporation or the Blender Foundation.
