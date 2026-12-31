# Motion polish for R15

Use this pass when a planted stance, two-handed weapon or change of direction needs closer control. Start with the timings and intended contacts. Match the reference lens and root first. Preserve a copy of the input. Use the same frames and camera for the next review.

The `polish` object lives on one actor. It works at all animation tiers and produces shared Blender and Studio poses. Omit it for the original sampling behavior. For R6 use the rigid `r6stance` and individual arm poses in [the timeline guide](timeline.md). When changing rigs, remove the R15 controls and refit the stance.

## Choose the smallest useful correction

- **A foot skates during a brace.** Set a plant interval and a world ankle point. Use a gap only when the foot actually lifts. Check the toe against a stable floor mark.
- **The figure floats between steps.** Put a short load just before the release. Move the hips toward the foot carrying weight. Follow a hit with a delayed dip, then let the hips settle before the upper body finishes its recovery. Use less travel and faster recovery for a lighter object.
- **A rear shin clips the floor.** Enable `shinFloor` and `rollRate`. The ankle can travel around the fixed toe. If that still fails, move the rear plant closer, reduce the load or change the yaw. Check the shoe mesh and all costume pieces separately.
- **A support hand slides unintentionally.** Lock the spacing with `staffSpan`. For an intentional regrip, keep the original staff track and omit the lock. Never fit a free wrist offset on a constrained arm.
- **A hand looks close but the blade misses.** Match positions and signed changes with [silhouette review](shadow.md). Inspect the approach, held frames and first frame after separation. Use world-space contact tests to resolve depth.

## Author a step

This example fits a 24-frame take with a root near `[0,2.66,0]`. Copy the fields into the actor. Indices are zero-based and inclusive.

```json
{
  "polish": {
    "plants": {
      "Left": [
        {"f": 0, "end": 4, "at": [-0.5, 0.35, 0]},
        {"f": 12, "end": 23, "at": [-0.5, 0.35, -0.58], "lift": 0.24, "yaw": -7}
      ],
      "Right": [{"f": 0, "end": 23, "at": [0.5, 0.35, 0.28], "yaw": 12}]
    },
    "transfer": 0.22,
    "loads": [{"f": 3, "peak": 8, "end": 13, "offset": [0, -0.10, 0.03]}],
    "heels": [{"side": "Right", "f": 10, "peak": 15, "end": 22, "degrees": 18}],
    "maxDrop": 0.18,
    "shinFloor": 0,
    "rollRate": 140,
    "pins": [14, 15]
  }
}
```

- Replace per-key `feet` with two complete `plants` tracks. They override actor-level `feet`. Each starts at 0 and finishes on the last frame. Leave at least one swing frame between consecutive plants on a foot. Use separate takes or directly key legs for flight.
- `at` gives the flat ankle position in studs. A flat sole on Y = 0 puts the ankle at 0.35. Yaw is in world degrees and defaults to the actor yaw. Changes use the shortest turn. The incoming plant's `lift` raises the toe path above the interpolated floor, default 0.2. The step eases to zero horizontal speed at both plants.
- `transfer` ranges from 0 to 1. During single support it draws the root horizontally toward the planted ankle, strongest at mid-swing. `loads` add eased world-space offsets with zero velocity at the ends and peak. Both default to off.
- `maxDrop` caps downward reach correction, default 0.25 studs. `pins` retain the authored root position on selected frames. Root pins do not freeze the heels, wrist solver or secondary motion. Keep swings, loads and heel changes outside a full pose hold. Use explicit secondary locks. Recheck contacts after each pass.
- `heels` roll from zero to a peak angle and back within one uninterrupted plant. The toe stays fixed. `shinFloor` adds enough toe roll to clear the block lower leg, up to 45 degrees. `rollRate` limits the rate in degrees per second by starting the roll earlier and easing it out later. It requires `shinFloor`. Actor cuts stop propagation. Check loop seams manually.
- A failed reach or clearance raises an error identifying the frame. Resolve it at the keys. Do not move a verified impact to silence a reach warning.

## Lock a two-handed grip

Use `"polish": {"staffSpan": 1.6, "maxGripShift": 0.10}` alone or merge those fields with the example. Each R15 actor key needs the existing `staff` pair, rear right wrist first and forward left wrist second, in shoulder-midpoint space. Choose a span measured on the intended grip pose, at least 0.52 studs. The solver retains shaft direction and finds the closest rear wrist satisfying both arms' outer reach bounds. The rear shift limit defaults to 0.15 studs. Check the shaft against the chest and the blade against the target again, including contact holds.

## Match landing effects and audio

For a flat left-foot landing at frame 12, add an effect like this to the take's `fx` array. Replace `Lead` with the actor ID. Use an offset of `[0,-0.17,-0.6]` for a toe-first landing. The effect releases into world space at that frame. Set the tier and color to suit the surface.

```json
{"kind":"footfall","f":12,"end":19,"actor":"Lead","part":"LeftFoot","offset":[0,-0.17,0],"count":9,"scale":0.7,"color":"FFC17A","accent":"694943","minTier":3}
```

Align a step transient to the landing, a short scuff to toe travel and a quieter gear rattle just after the weight settles. Listen to the mix with and without the blade sounds.

## Verify the result

Run `build.py` and `check.py` as described in [the build guide](build.md). A polished take includes `motion-report.json`. Values are in studs unless labeled degrees.

1. Inspect the worst toe and grip residuals, rear-wrist shift and root drop. The residual tests compare solved world transforms with the requested constraints. A planted toe can stay fixed while the heel rises.
2. Review `outsideSupport` at rest and around direction changes. The estimate projects volume-weighted rig centers over the convex hull of planted soles or toes. It excludes gear and inertia. Negative margins are common in a moving lunge or during single-toe support. Inspect these frames in context. A sustained lean at rest calls for a stance edit.
3. Compare `contacts.json` and the rendered masks before and after. Verify that any intended change in silhouette happens away from protected poses. Render a side view without effects and check the full-speed shot with sound. Preserve both versions for a requested comparison.
