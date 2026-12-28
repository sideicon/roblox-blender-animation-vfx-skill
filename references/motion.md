# Secondary motion and reusable moves

Use this for a living idle, a change of stance, walk, run, strike, slash or a sequence that settles naturally. Work from the user's rig and setting whenever supplied.

```text
python scripts/moves.py combo movement.json
python scripts/build.py movement.json movement --tier 3 --optimize auto
python scripts/check.py movement
python scripts/moves.py run run.json --rig R6
python scripts/build.py run.json sprint --animation-tier 4 --sfx-tier 2
```

| Preset | Purpose |
| --- | --- |
| `idle` | Relaxed breathing loop with weight shift and a small gaze change |
| `guard` | Guarded loop with raised hands and a quicker shoulder response |
| `transition` | Relaxed stance to guard with an anticipatory dip and settle |
| `walk` or `run` | In-place cycle with alternating contacts, vertical travel, opposing arms and footfall markers |
| `jab` | Short anticipation, planted punch, held contact and return |
| `slash` | Hilt, guard, blade and edge parented to the hand, sweeping from load through recovery |
| `combo` | Relaxed idle, transition to guard, overhead slash and settle |

Open the generated JSON and adjust stance, spacing, handedness, prop size, camera, actor and stage. Each command writes a fresh file. To use a move in an existing project, copy the appropriate actor keys, contact targets, secondary settings, props and events into its time range. Offset all frames and gains together. Recheck scale, actor IDs and attachment names. Cast the move again on the second rig. Its rigid arms and shorter reach need their own angles.

## Layer motion on an existing take

For a whole build, use `--secondary idle`, `guard`, `move`, `attack`, `auto` or `off`. A CLI preset overrides changes while retaining configured strength, pins, exclusions and locks. For a per-actor schedule, put this on the actor. Frame indices are zero-based, `period` is seconds, `phase` is measured in cycles and `blend` is frames.

```json
{
  "secondary": {
    "mode": "idle",
    "amount": 0.85,
    "period": 3.0,
    "phase": 0.12,
    "changes": [
      {"f": 18, "mode": "guard", "blend": 12},
      {"f": 46, "mode": "attack", "blend": 8},
      {"f": 80, "mode": "guard", "blend": 12}
    ],
    "pins": [60, 63],
    "locks": [[64, 69]],
    "exclude": ["RightHand"]
  }
}
```

- `auto` staggers head, torso and arms between existing keys. The responsible joints ease back to authored poses at the key frames. Tier 3 adds swing arcs. Tier 4 adds decaying recoil and fine wrist motion. `attack` is a stronger action preset. `idle`, `guard` and `move` include continuous breathing or stride phases that can offset a key. Tier 1 and `off` keep only the underlying authored motion.
- Start with `amount` around 0.5 to 1. It accepts 0 to 2. Shift the phase across actors in a crowd. Use `pins` for exact beats and `locks` for whole intervals, including the final frame of a freeze. Both taper into the neighboring motion. `exclude` suppresses the named joint's local offsets. Parent motion still carries a child. Pin the chain or use `off` for a tightly matched prop silhouette. Grips solved by IK retain their arm solution and do not receive torso offsets.
- Author anticipatory compression, load transfer and actual landings as keys. Preserve the reference hold and cut boundaries. For in-place walking and running the game supplies forward travel. Match game speed to stance travel, then check the planted foot against the ground. The R6 leg swing is a rigid approximation.
- A layer of kind `ribbon` accepts `offset`, `axis`, `r6offset` and `r6axis` in the socket part's local space. An offset replaces the socket offset. Use `"smoothPath": true` for a curved sweep through the recorded path. Check at the blade tip and at the edge of the swipe. Keep a short history through sudden stops.
- The generator sets `"loop": true` for cyclic takes. The Studio native sequence closes with a copy of frame zero at the cycle boundary. The move player loops these until stopped. A cutscene plays once unless requested otherwise. Pass `{loop = false}` for a single cycle, `{fadeIn = 0.12}` to blend from the outgoing joints or `{props = false}` if the character already has its own sword. Only extras explicitly tagged `"moveProp": true` appear during a move. Cutscenes include the authored extras as usual.
- Compare start, end and wraparound in motion. Look for double steps, wrist flips, knee reversals, a weapon below the floor, a frozen torso and slipping feet. Use [shadow review](shadow.md) to check a swing against a reference. For a clip match, treat secondary action as optional and keep it only where it helps the measured pose.
