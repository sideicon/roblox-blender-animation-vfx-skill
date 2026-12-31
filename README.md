# Roblox Animation & VFX in Blender

**Very early beta · v0.7** · [Apache 2.0](LICENSE) · Codex and Claude

Turn a clip or an original brief into an editable Blender scene, a video with synchronized effects and sound, and an optional Roblox Studio package. Choose R15 or R6, review the poses, then refine the motion, camera and effects together.

[Install for Codex or Claude](#install) · [Compare all four tiers](#compare-all-four-tiers) · [Rig references](#rig-references) · [Setup guide](references/build.md)

## Armageddon · Eclipse Crown

An R15 knight summons two wings of light, cleaves the causeway and sends ten blades after the watchman. This silent excerpt contains bright effects and fast cuts.

[![An armored knight draws a greatsword, unfurls luminous wings and sends a volley of blades across an observatory toward the watchman.](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/c59da2e7c45349c914eb3f44e16e76489633c6b6/previews/eclipse-crown.gif)](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/c59da2e7c45349c914eb3f44e16e76489633c6b6/previews/eclipse-crown.gif)

The full 14-second film uses 19 shots and 179 sound cues. The scene and characters were built for this showcase. The installers include neutral rigs and the reusable tools for staging your own sequence.

## What’s new in v0.7

- **[3D orbit in every new replay](references/orbit.md)** lets you pause on a hit, press **O** and drag around the action. Follow either fighter, inspect a target from above or hide effects to check a grip. Press **O** again to see the same instant through the film camera. Orbit uses simplified geometry and WebGL 2. The movie still works without WebGL.
- **[Staggered attacks](references/volley.md)** form blades, shards or orbs around a joint. Each one follows its own arc to a moving or fixed target. Time the impact sounds, camera recoil and final burst independently of the number of visual layers.
- **[Impact review](references/orbit.md#catch-hidden-impacts)** flags off-screen hits and stage boxes that can hide a contact. Build a shot board with `--impacts` to inspect those frames together.
- **[Studio moves](assets/studio-use.md)** now equip weapon and shield pieces by default when you mark their roles. You can opt out for avatars that already carry the prop.

Upgrading from v0.2? This release also includes [foot plants and two-handed grips](references/polish.md), [combat reactions and camera direction](references/direction.md), [eye acting, cloth and water](references/resonance.md), and [projected punches, hit stops and side-by-side review](references/kinetic.md).

## Showcase

These original R15 animations were rendered in Blender. The silent loops contain bright effects and fast cuts. Select a GIF to see it at full size.

### Compare all four tiers

**Tidebreak** uses the same camera and timing in all four panels. Watch the energy gather between the hands, then follow the beam across the water.

[![Synchronized Tidebreak beam attack in four panels. Core and Action appear above Cinematic and Showcase. Each tier adds detail to the charge, beam and impact.](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/2c0b47a841accc5bedd5b2930274ba5b7ac7678a/previews/tidebreak-tiers.gif)](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/2c0b47a841accc5bedd5b2930274ba5b7ac7678a/previews/tidebreak-tiers.gif)

**Core** shows the beam and impact. **Action** adds a spiral and flying debris. **Cinematic** adds lightning and a wake across the water. **Showcase** layers in more arcs, sparks and pressure rings.

The sound changes too. These four renders use **6, 18, 29 and 47 sound cues**, respectively. You can [set motion, effects and sound separately](references/quality.md).

### Stormglass · Sword and shield vs. two-handed glaive

[![Vesper leaps above the arena and strikes Sol’s shield, sending blue and gold sparks across the sundial](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/stormglass.gif)](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/stormglass.gif)

Watch the glaive tip stay on the shield as Sol sinks under the strike. The blue ring turns with the shield, then expands as Sol pushes back.

| Tidebreak · Energy beam | Moonfall · Blade trails |
| --- | --- |
| [![Blue energy gathers between a fighter’s palms and launches across the water](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/tidebreak.gif)](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/tidebreak.gif) | [![A cyan saber and an amber glaive sweep into a clash in a moonlit courtyard](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/moonfall.gif)](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/moonfall.gif) |
| The charge follows both hands. A pressure wave lifts water along the beam’s path. | The trails trace the full cutting edges and taper as the weapons lock. |

<details>
<summary><strong>Gatebreak · Watch two ways to block a glaive</strong></summary>

[![A shield fighter braces against a glaive thrust, then turns a second attack off the rim at sunset](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/gatebreak.gif)](https://raw.githubusercontent.com/sideicon/roblox-blender-animation-vfx-skill/54fcb627cf2693fcd9088ba6dd98640dab51c78d/previews/gatebreak.gif)

The first thrust stops at the center of the shield. On the second attack, the defender turns the rim to guide the blade away.

</details>

[Stage a fight and review the replay](references/showcase.md) · [Build a two-handed beam](references/beam.md) · [Choose a detail tier](references/quality.md)

## Rig references

![Neutral R15 and R6 model references](assets/rigs/comparison.png)

[Static pose template](assets/template.json) · [Model references](assets/rigs) · [Setup](references/build.md) · [Choreography and replay](references/showcase.md)

## Install

Choose the app you use. The skill folder stays named `roblox-blender` so existing prompts keep working. **For local rendering, use Claude Code or Codex** on a machine with Blender or its Python runtime. See the [setup guide](references/build.md) for dependencies.

| App | Download | Start a request |
| --- | --- | --- |
| [Claude Code](#claude-code) | [Claude skill ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.7.0-beta.1/roblox-blender-claude.zip) | `/roblox-blender` |
| [Claude on the web](#claude-on-the-web) | [Upload-ready ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.7.0-beta.1/roblox-blender-claude.zip) | Ask Claude to use the Roblox Blender skill |
| [Codex](#codex) | [Codex skill ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.7.0-beta.1/roblox-blender.zip) | `$roblox-blender` |

### Claude Code

Run this command to install the skill for your account. Alternatively, extract the Claude ZIP into `~/.claude/skills/` so the file is at `~/.claude/skills/roblox-blender/SKILL.md`.

```sh
git clone --depth 1 https://github.com/sideicon/roblox-blender-animation-vfx-skill.git "$HOME/.claude/skills/roblox-blender"
```

For just one project, use `.claude/skills/roblox-blender` in that project instead. Start a new Claude Code session and type `/roblox-blender`. See [Claude Code skills](https://code.claude.com/docs/en/skills) for discovery and scope.

### Claude on the web

1. Download [roblox-blender-claude.zip](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.7.0-beta.1/roblox-blender-claude.zip) and keep it zipped.
2. Open **Customize → Skills → + → Create skill → Upload a skill**. Select the downloaded ZIP and enable the skill.
3. Start a chat and ask Claude to use the Roblox Blender skill. Try an original brief or provide frames and timing notes from a clip you have permission to use.

Both packages contain the reference models, scripts and a neutral template. Hosted Claude sessions may lack the Blender runtime or access to files on your computer. In that case, ask for a shot plan and a `take.json` to build locally. See [Anthropic's upload instructions](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

### Codex

Run this command or extract the [Codex ZIP](https://github.com/sideicon/roblox-blender-animation-vfx-skill/releases/download/v0.7.0-beta.1/roblox-blender.zip) into `~/.codex/skills/`. Check for `~/.codex/skills/roblox-blender/SKILL.md` and restart Codex.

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
| Offline replay | 3D orbit, chapter loops, frame stepping, motion paths, cue jumps and optional before-and-after wipe |
| Review | Measured contact windows, lens crossings, effect counts and optional reference silhouette comparisons |
| Take | A JSON timeline you can edit and rebuild for a different rig or timing |
| Optional Studio files | Preview place, insertable model, cutscene and reusable move |

**Studio is optional.** Use `--blender-only` to skip Studio packaging. Blender-specific shaders and detailed effects stay in Blender. The Studio player needs approved audio IDs, and live playback has not been verified in this beta.

## Start from a neutral rig

Use Python 3.11 in a virtual environment. Run these commands from the installed skill directory. The template holds a single pose for one second and contains no authored motion, effects or audio.

```sh
python -m pip install -r requirements.txt
python scripts/build.py assets/template.json output/neutral
python scripts/check.py output/neutral
```

Open `output/neutral/animation.blend`. Keep the adjacent rig folder with it. Add `--rig R6` and change the output folder to try the six-part rig. Make your own copy of the template outside this repository and follow the [timeline guide](references/timeline.md) to add keys, cuts and cues.

## Choose detail and playback

Choose **Core**, **Action**, **Cinematic** or **Showcase** independently for motion, VFX and SFX. Studio playback has a separate automatic, mobile, balanced or full setting. Start with automatic playback and check the effect budget on your intended device.

## Build a weapon study

```sh
python scripts/combat.py block,deflect,bash,slash output/guard.json --weapon saber --shield buckler
python scripts/build.py output/guard.json output/guard --tier 4 --optimize auto
python scripts/check.py output/guard
```

Use `--shield kite` for a heavier guard. Try `sweep,thrust,slash` with `--weapon glaive` and no shield for a two-hand study. Both rigs support individual studies.

Render your own study and save an offline replay with the movie embedded.

```sh
python scripts/render.py output/guard --width 960 --samples 6 --cull
python scripts/media.py encode output/guard --embed-replay
```

Open `output/guard/film.html`. Pause during the swing, press **O** and drag to inspect the shield from the side. Try the [eight-blade study](references/volley.md#first-study) for a second example.

## Customize and give feedback

To check changes from a repository checkout, run `python -m unittest discover -s tools` with the Blender Python runtime. The tests cover blade attachment, paired rigs, lens crossings, impact timing, motion, orbit data and offline replay generation. For the full motion study, run `python scripts/audit.py output/matrix.csv --tiers 1 2 3 4`.

- [Detail and playback](references/quality.md) explains the four creative tiers and the independent performance settings.
- [Weapon studies](references/combat.md) covers effort, timing and off-hand shields.
- [Reference review](references/shadow.md) compares silhouettes and grip-to-tip motion.
- [Secondary motion](references/motion.md) covers idles, locomotion and follow-through.

- [Timeline guide](references/timeline.md) covers poses, sound cues, camera cuts and effects.
- [VFX guide](references/layers.md) covers branching lightning, trails, cracks, wakes and splashes.
- [Build and review guide](references/build.md) explains how to compare the render with your clip.

[Report a bug](https://github.com/sideicon/roblox-blender-animation-vfx-skill/issues/new/choose) with your rig, Blender version, steps to reproduce, and the first affected frame. A small original example helps. Remove private paths and footage you cannot share.

## License

Released under the [Apache License, Version 2.0](LICENSE). This independent project is unaffiliated with Roblox Corporation or the Blender Foundation.
