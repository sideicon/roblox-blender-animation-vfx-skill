# 3D orbit and impact review

The replay’s film and orbit modes share a frame clock. Every new R15 or R6 build bakes the sampled pose, props, shared effect tracks and stage into `orbit.json`. Encoding embeds those transforms in the replay page, even when the video is linked separately. WebGL 2 draws simplified geometry offline. Blender lighting, mesh passes, deformers and the rendered camera are visible in film mode.

## Deliver a replay

```sh
python scripts/build.py path/to/take.json output/scene
python scripts/check.py output/scene
python scripts/render.py output/scene --width 1280 --samples 10
python scripts/media.py encode output/scene --embed-replay
```

The last command creates `film.mp4` and a self-contained `film.html`. Omit `--embed-replay` to link the adjacent movie. To make another page from a build, use `python scripts/replay.py output/scene --embed --out output/alternate.html`. Encoding an existing replay needs no browser server or Blender session. Keep `replay.json`, `orbit.json` and any `performance.json` together for re-encoding. Older projects without orbit data can still play in 2D. Rebuild their source with the current skill for orbit.

### Review controls

| Control | What to inspect |
| --- | --- |
| **O** or **3D orbit** | Switch views on the current frame without changing speed or restarting audio. Drag to rotate, scroll or pinch to zoom. Double-click or select **Reset view** to restore the angle. |
| **Follow**, an actor’s name, **Full scene** | Follow moving action, lock onto a character or inspect spacing across the whole take. |
| **Side**, **Overhead** | Look along the world X axis or down from above. Both keep your focus and zoom. Drag to adjust from there. |
| **Effects**, **Trails**, **Stage** | Isolate the body and held props. Compare against visible effects. Buttons appear for available groups. |
| **Space**, **← / →**, **[ / ]** | Pause, advance one frame or step between cues. Quarter speed and chapter loops work in both views. |
| **B** and the colored path buttons | In film mode, project the selected weapon, hand or projectile into the camera. History resets at cuts. |
| **A** and **W** | Compare paired movies when supplied. These return to film mode. Orbit follows the current render, so switch to **After** before reopening it. |

An optional fixed focus helps inspect a remote target after a projectile disappears. Add this to the take, preserving existing replay titles and chapters.

```json
"replay": {
  "orbitTargets": [
    {"name":"West gate","at":[0,4,-22],"radius":5}
  ]
}
```

Use world coordinates in studs. Radius sets the scale of the inspection view. Rotation and zoom happen locally and never change the exported camera. Avoid publishing private geometry in a replay. `"replay":{"orbit":false}` skips the bake. `--no-orbit` on either encode or replay leaves the geometry out of the page. WebGL failures preserve the movie and ordinary replay controls.

The preview limits the transform buffer to 64 MiB. It keeps the sampled bodies, equipment and shared stage first, then prioritizes face and cloth tracks and lower-cost effects. The page indicates reduced geometry. If even the core scene exceeds the limit the build keeps the 2D replay. Studio quality profiles are separate from this review limit.

## Catch hidden impacts

Select **Side** to check the distance between weapon and target, switch off the effects to see the hands, then return to the film to judge timing and framing. `check.py` compares saved orbit transforms against the sampled tracks. A correct orbit position can still be hidden by a pillar in the shot.

```sh
python scripts/board.py output/scene --impacts --plan
python scripts/board.py output/scene output/impacts --impacts
```

The first command lists zero-based render indices. After rendering, the second creates sheets and an `index.json` for spatial cues. Check `sightlines` in `replay.json` for off-screen contacts, edge framing or a named blocking stage box. This casts one ray to the cue position. Boxes containing the target itself are exempt. Curved meshes, foreground actors, translucent effects and the rest of the silhouette still need visual review. Inspect neighboring frames and each side of the cut before moving a camera or a prop.
