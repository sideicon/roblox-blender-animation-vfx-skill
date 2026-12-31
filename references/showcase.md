# Staging a fight and reviewing the replay

Start with the performer who sets the distance. Key the other actor against that reach. Render one clean side view, then the intended lens. A useful test is whether a viewer can tell who led the attack, who made contact and which way the next move can go with trails and sound disabled.

## Check the choreography

| Action | What to inspect |
| --- | --- |
| Cut | Sweep the entire edge. Taper its trail when the weapons lock. |
| Dodge | Check clearance against the head, hair and shoulders from a second camera. |
| Bind | Keep the contact point coherent as both wrists move. Release sparks along the crossing and let the shoulders take the load. |
| Shield | Check the boss, rim and body separately, including the lower point when the knees bend. |

Indices here start at zero. Blender and the replay's F counter start at one. No frame references are measured from a GIF.

## Make the weapon dictate the movement

- **Saber.** Show a line from the grip through the edge. Let the wrist turn the blade into a compact return after the cut. Catch a parry closer to the guard where the blade has leverage. Keep the elbow available for the answer. The saber preset separates the outward cut, return and parry. See [Alfred Hutton, Cold Steel, wrist exercises and guards](https://amhebatesta.fr/wp-content/uploads/2018/09/atelier-sabre-hutton-1889-cold-steel.pdf#page=14).
- **Glaive and spear.** Leave visible separation between the hands. Rotate the torso through a large cut, guide with the forward hand, and let the rear hand drive or brake. For a thrust, shorten the windup and keep the point on its line. The [Nippon Budokan naginata guide](https://www.nipponbudokan.or.jp/pdf/shidosho/naginata/Naginata-02.pdf#page=5) and [overview](https://www.nipponbudokan.or.jp/pdf/english/201608/Introduction-of-Budo-Disciplines%206.pdf) inform the long-handled motion by analogy. Glaive designs and traditions vary.
- **Shield.** A small buckler can travel with the sword hand to cover the opening as the sword recovers. Study the paired positions in [the Royal Armouries I.33 manuscript overview](https://shop.royalarmouries.org/blogs/news/introducing-the-i-33-sword) and [sword and buckler study](https://www.therionarms.com/articles/Schwert_Buckler_v050606.pdf#page=1). A kite shield needs room for the lower point as the knees bend. Turn the board on a deflection, absorb a block through the elbow and legs, and hold back the weapon hand during a bash.
- **Spacing.** Set the load, final free frame, contact, release and return as separate poses. Use acceleration into the path, linear spacing through a fast pass, and braking after the stop. A thrust that glances should keep travelling. A sustained bind needs matching near-side pressure from both actors. Use [the combat presets](combat.md) as editable examples.

On R15, each `staff` key holds two XYZ wrist targets, right then left, in shoulder-midpoint space. The two wrists determine one rigid shaft. Use `staff` on every key of a supported interval. Keep the wrists at least 0.52 studs apart, within 1.53 studs of their respective shoulders and behind the cutting head. Avoid independent arm corrections during the solve. R6 uses a rigid-arm approximation. The off-hand `guardFace` field is the shield hand's rotation relative to the upper torso in degrees.

## Author a paired test

Run from the skill folder with the [runtime](build.md) ready. Use fresh destinations.

```sh
python scripts/guard.py pair.json

# Add choreography to pair.json before rendering.
python scripts/build.py pair.json output/gate --tier 4 --optimize auto
python scripts/check.py output/gate
python scripts/render.py output/gate --width 1152 --samples 6 --cull
python scripts/media.py encode output/gate --embed-replay
python scripts/media.py preview output/gate gallery/study.gif --start 0 --end 23 --poster 12 --width 496
```

For a silent first pass add `--blocking` and use a separate project. Check the silhouette at each attack, both sides of a cut and the deepest dodge.

The builder compares the oriented boxes of opposing actors in world space at every output frame. Mark the striking pieces of `extras` with `"role":"weapon"` and guard pieces with `"role":"shield"`. Body contacts include clothing and other extras. A hit record names both parts, the actor pair, the approximate point and overlapping depth in studs. Read `contacts.json` for every result, including simultaneous hits. A contact is a geometric overlap at a sampled instant. Rounded parts, bevels, fast movement between samples and deliberate brush contacts need visual review. Increase the sampling rate for a very fast pass. Server gameplay decisions stay separate.

When the intended windows are known, add this field to the take. End indices are inclusive. Weapon pairs are symmetric for `blade`. For `shield` and `body`, the actor carries the striking weapon. An empty list requires a clean miss throughout. Omitting the field reports overlaps without enforcing them.

```json
{
  "expectedContacts": [
    {"actor":"Lead","target":"Guard","kind":"shield","f":10,"end":12}
  ]
}
```

Check `nearCamera` for a weapon, shield or load that crosses the center ray within 1.75 studs of the lens. A deliberate wipe may be fine. Inspect adjacent frames as well as the reported one.

A discrepancy stops the build with `missing` and `unexpected` entries in the report. Look at the preceding frame before moving the wrist or root. Preserve the authored contact times whenever the reference requires them. Rebuild into a fresh folder. Do not fit a miss by adding a spark.

## Put the light on the edge

Use `blades.stroke()` for the generated equipment. For a custom sword measure the guard-side start and point on the actual avatar, in the holding part's local coordinates. A `blade` entry in `layers` needs both, plus a three-stop emission palette. Use the local R6 arm offsets if targeting both rigs. Choose the edges of the metal head for a polearm. Exclude the haft.

```json
{
  "id":"Cut01","kind":"blade","actor":"Kite","part":"RightHand",
  "near":{"offset":[0,-0.52,-0.28],"r6offset":[0,-1.22,-0.26]},
  "far":{"offset":[0,-2.55,-2.20],"r6offset":[0,-3.31,-2.11]},
  "f":11,"end":26,"length":4,"velocity":0.37,"protect":"Kite","minTier":2,
  "palette":[["DFFFFF",3.6],["22C5FF",2.1],["FF9B29",1.75]],
  "gain":[[11,0],[15,0.84],[19,1],[26,0]],"filaments":2
}
```

Blender interpolates the grip rotation and translation four times per frame. The leading row spans the edge. Older rows taper with age, speed and proximity to the eyes. The saved-scene check compares both ends at every active frame within 0.00025 studs. Native [Roblox Trails](https://create.roblox.com/docs/effects/trails) use a pair of local attachments, age-based width and transparency, and a shorter lifetime on lower budgets. They sample during playback, so their appearance varies with frame rate. [Trail:Clear](https://create.roblox.com/docs/reference/engine/classes/Trail#Clear) removes stale geometry on restarts and large position jumps. Use the camera overlay for trajectory inspection. It draws the measured grip and tip even through an occluder.

Place sparks and their sharp sound at first contact. For a shield use the moving `ward` ring on the center, a released burst, then lighter moving sparks along the rim. Tune the ratio of the `board` thump and `steel` ping to the shield. Leave a few frames for the strap or gear to settle. For a blade lock, `bind` follows an authored world-space `path` with one point for each locked frame. Separate that track from free sparks, floor spray and trailing cloth. Use `silk` at a fixed costume point and `petals` for sparse ambient depth.

## Review and share

Check the duel in [3D orbit](orbit.md) with **O**. Pause on a catch, hide effects and trails, then rotate until you can see the edge and both wrists. Select a fighter to follow the recovery. Check the same frame in the movie for obstructions. For a [volley](volley.md), inspect the first, middle and final arrivals, then the gap before the finisher. Use `board.py --impacts` to review the camera at every spatial cue.

`media.py encode` also writes a local HTML replay by default. Keep the matching MP4 next to it. `--embed-replay` puts the movie inside the HTML for a single portable file. `--no-replay` skips the page. For an existing build, run `python scripts/replay.py output/gate --video output/gate/film.mp4 --embed --out gallery/gate.html`. Older projects without `replay.json` need the Blender Python runtime to resample the take. The player runs offline and needs H.264 support.

Use **Space** to play or pause, **← / →** to step, **[ / ]** to seek to cues and **B** to show paths. Choose a chapter to loop it, **Esc** to leave the loop, or **Full sequence** to restart. Motion paths reproject up to five earlier samples from the current camera and reset on a cut. The legend covers weapon probes, the shield boss and rim, bare hands or a beam. Cue marks can be authored effect onsets even when no actors overlap. Contact labels come from the geometry report.

Add `"replay":{"title":"Review","chapters":[[0,"Brace","Watch the point."],[12,"Turn","Follow the rim."]]}` to customize the chapter list. Start at zero and use increasing indices. Without chapters, the tool uses action beats, camera cuts or markers.

For a showcase GIF, choose a short range with anticipation, readable contact and release. Pick a full-resolution still where both poses, the weapon direction and the principal effect are visible together. The exporter samples every second frame by default and replaces authored impact grades with adjacent samples. Review the result for flashes and readable contrast. Provide a descriptive alt text and a static link. [GitHub displays GIFs](https://docs.github.com/en/repositories/working-with-files/using-files/working-with-non-code-files) and supports [relative image paths in Markdown](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github). Keep source footage, paths and private assets outside public examples. Only publish with explicit approval.
