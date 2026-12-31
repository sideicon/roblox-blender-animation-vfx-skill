# Staggered projectiles and finishers

Use `volleys` for a fan of summoned blades, energy shards or orbs. Use [a strike](kinetic.md) for a single punch or projection from a weapon tip. Author the body movement, camera and target first. The volley follows a chosen joint during formation and samples the intended destination for each arrival.

## First study

Run the following with Python in the skill directory. It copies the neutral template into a new project outside the skill. Add poses to the source for a full performance.

```python
import json
from pathlib import Path

t = json.loads(Path("assets/template.json").read_text())
t.update(name="Volley study", frames=72, detail=4, optimize="auto", compactStudio=True)
t["camera"] = [
    {"f": 0, "eye": [10, 5, -19], "at": [0, 4.4, -1], "fov": 42},
    {"f": 25, "eye": [14, 6, 1], "at": [0, 4.2, -5], "fov": 51, "cut": True}
]
t["volleys"] = [{
    "id": "Halo", "actor": "Lead", "part": "Head",
    "f": 2, "release": 14, "hit": 28, "count": 8, "interval": 3,
    "to": [0, 3, -10], "shape": "blade", "radius": 4, "arc": 2.2,
    "length": 2.6, "colors": ["5AF5FF", "FF496C", "FFF7CA", "F8BC57"],
    "finish": 56, "kick": 0.28, "db": -4
}]
t["replay"] = {"orbitTargets": [{"name": "Gate", "at": [0, 3, -10], "radius": 4}]}
with Path("../volley-study.json").open("x") as out:
    json.dump(t, out, indent=2)
```

```sh
python scripts/build.py ../volley-study.json ../volley-r15
python scripts/check.py ../volley-r15
python scripts/build.py ../volley-study.json ../volley-r6 --rig R6 --optimize mobile
python scripts/check.py ../volley-r6
```

## Timing and anchors

* **Formation** starts at `f`. The fan fills from alternating sides. Each projectile follows the owner until its own launch. Use a named `part` with a local `offset` and optional `r6offset`. The default is the head center. Check clearance during the turn.
* **Timing** uses integer take frames starting at zero. The first projectile starts flying at `release` and its leading point reaches the target on `hit`. Shot number `i`, counting from zero, adds `i × interval` to both. Use 1–24 shots and a positive interval. The last contact must fit the timeline. Markers include the launch and every hit.
* **Aim** uses either `"to":[x,y,z]` in world studs or `"target":"Defender"` with optional `targetPart`, `targetOffset` and `targetR6Offset`. The default target joint is the upper torso, mapped to the torso on R6. Each path converges on that actor’s sampled pose at its own hit frame. This is a pre-authored sequence. Gameplay targeting and damage remain outside the animation.
* **Style** accepts `blade`, `shard` or `orb`. Adjust the fan radius, signed arc and projectile length in studs. The colors are two alternating energies, a bright core and trim. Cinematic adds a tapered film trail. Showcase adds a curling filament and debris accents. The Studio version uses shared geometry and lighter trail segments. Quality changes preserve hit count and timing.
* **Finish** is optional. Allow at least three frames after the last hit for contraction and leave about 21 frames after the finish to see the complete blast. A short gap in the audio before the burst can give it weight. `kick` adds camera recoil from 0 to 2 that stops at cuts. The default is zero. Preserve the reference camera when matching footage.
* **Sound** follows the flight and impact positions in stereo. Use `db` for gain or `"sound":false` to score the volley yourself. The sound tier controls pass, impact, weight and debris separately from VFX. Use a distinct attack, travel and decay for the main weapon.

## Check the result

Inspect `performance.json` for the measured launch and hit errors of each leading point. Use [3D orbit](orbit.md) to inspect the volley from above, then isolate each path in film view. Check the face during formation and the gap between the moving tip and the target. A marker authorizes no gameplay hit.

For a hand-held weapon mark every hilt, guard, edge and tip extra with `"role":"weapon"`. Shield pieces use `"role":"shield"`. These equip automatically in the Studio move. An explicit `"moveProp":false` keeps a piece in the cutscene only. Test the grip, tip, trail window, replay, retrigger and cancellation on a matching rig. Use `props=false` in the player when the avatar already has a weapon.
