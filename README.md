# Roblox Animation & VFX in Blender

> [!WARNING]
> **This is a very early beta version.** Expect rough edges, especially with custom avatars, fast cuts, and Roblox Studio playback. Work on a copy of your project and preview the motion before committing to a full render.

Use **Codex or Claude** to turn a reference clip or an original move into an editable Blender animation with Roblox-style characters, moving cameras, layered VFX, and original sound effects.

[![Tidebreak, a fighter casting a blue energy beam across a flooded causeway](assets/tidebreak.jpg)](assets/tidebreak.mp4)

**[Watch Tidebreak](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/main/assets/tidebreak.mp4)** · [Explore the shot breakdown](references/tidebreak.md) · [Compare the rigs](assets/rigs/comparison.png)

Tidebreak runs for 7.5 seconds at 24 fps. Watch the charge follow both hands and the water split beneath the beam. The video includes three brief flashes. Use `--soft-cuts` when building to omit the high-contrast impact frames and screen-edge streaks.

## Install

Choose the app you use. The skill folder stays named `roblox-blender` so existing prompts keep working. **For local rendering, use Claude Code or Codex** on a machine with Blender or its Python runtime. See the [setup guide](references/build.md) for dependencies.

| App | Download | Start a request |
| --- | --- | --- |
| [Claude Code](#claude-code) | [Claude skill ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.1.0-beta.2/roblox-blender-claude.zip) | `/roblox-blender` |
| [Claude on the web](#claude-on-the-web) | [Upload-ready ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.1.0-beta.2/roblox-blender-claude.zip) | Ask Claude to use the Roblox Blender skill |
| [Codex](#codex) | [Codex skill ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.1.0-beta.2/roblox-blender.zip) | `$roblox-blender` |

### Claude Code

Run this command to install the skill for your account. Alternatively, extract the Claude ZIP into `~/.claude/skills/` so the file is at `~/.claude/skills/roblox-blender/SKILL.md`.

```sh
git clone --depth 1 https://github.com/sideicon/roblox-blender-animation-vfx-skill.git "$HOME/.claude/skills/roblox-blender"
```

For just one project, use `.claude/skills/roblox-blender` in that project instead. Start a new Claude Code session and type `/roblox-blender`. See [Claude Code skills](https://code.claude.com/docs/en/skills) for discovery and scope.

### Claude on the web

1. Download [roblox-blender-claude.zip](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.1.0-beta.2/roblox-blender-claude.zip) and keep it zipped.
2. Open **Customize → Skills → + → Create skill → Upload a skill**. Select the downloaded ZIP and enable the skill.
3. Start a chat and ask Claude to use the Roblox Blender skill. Try an original brief or provide frames and timing notes from a clip you have permission to use.

The upload includes the scripts, both rig references and the example timelines. The demo movie is linked separately. Hosted Claude sessions may lack the Blender runtime or access to files on your computer. In that case, ask for a shot plan and a `take.json` to build locally. See [Anthropic's upload instructions](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

### Codex

Run this command or extract the [Codex ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.1.0-beta.2/roblox-blender.zip) into `~/.codex/skills/`. Check for `~/.codex/skills/roblox-blender/SKILL.md` and restart Codex.

```sh
git clone --depth 1 https://github.com/sideicon/roblox-blender-animation-vfx-skill.git "$HOME/.codex/skills/roblox-blender"
```

If you use a custom `CODEX_HOME`, install under its `skills` directory.

## Try a first animation

Start with the command for your app above, then add a prompt like this one.

> Use the attached clip to animate an R15 fighter. Match the cuts, poses and camera as closely as the rig allows. Show me a silent blocking pass before adding effects. Keep the charge between the hands and leave the impact at the target. Deliver a Blender project and MP4 with original sound effects only.

Choose **R15** for articulated elbows and knees or **R6** for rigid limbs. Keep private source clips and generated output outside the skill folder. Review any files you plan to publish before sharing them.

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

For a headless build, use Python 3.11 in a fresh virtual environment. Run these commands from the directory containing `SKILL.md` with the environment activated. The Blender Python package is a large download. If you already have Blender 4.5 LTS, see the [Blender command-line instructions](references/build.md) for the alternative setup.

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

[Report a bug](https://github.com/sideicon/roblox-blender-animation-vfx-skill/issues/new/choose) with your rig, Blender version, steps to reproduce, and the first affected frame. A small original example helps. Remove private paths and footage you cannot share.

## License

Released under the [Apache License, Version 2.0](LICENSE). This independent project is unaffiliated with Roblox Corporation or the Blender Foundation.
