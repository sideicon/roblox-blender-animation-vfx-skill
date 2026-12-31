# Shadow copy review

Use a shadow copy when the user wants a close match to footage, especially for a sword, staff, hand path, prop spin or brief contact. Build a silent 3D block with the real cuts, camera and aspect. The test measures visible 2D coverage at the same time. A matching outline from one camera cannot establish unseen depth, occluded geometry or a unique pose.

## Make comparable masks

1. Inspect the uploaded clip at each shot boundary and through the fastest movement. Choose the project's FPS and map both sides to the same canvas. Use a single shot or mark all cut frames. Preserve the framing, floor, lens and screen direction. Never center the masks independently.
2. Isolate the source with a matte video, numbered PNGs, clean plate, key color, alpha or traced vertices. Check the mask itself before trusting a score. Clothing, light streaks, fingers and motion blur can contaminate a thin blade. For busy footage trace the outline yourself or use a supplied matte. If the outline is hidden, flag that interval. Do not claim a perfect reconstruction from a filename or an unverified threshold.
3. Render the Blender actor with no lighting, FX or set. Add `"role": "weapon"` to the relevant actor extras before building. Use a fresh folder per pass. A selection is occluded by other parts of the same actor by default. Other actors and background geometry are excluded. Use `--xray` only for a separate diagnostic of hidden motion. Choose `--parts Blade Edge Spine Tip` to exclude the handle, or select individual body joints with their actual rig names.

```text
python scripts/render.py project --matte Kite --width 640 --samples 3 --folder figure
python scripts/render.py project --matte Kite --role weapon --width 640 --samples 3 --folder weapon
python scripts/shadow.py source.mp4 project/frames comparison --source-mask traced --candidate-mask project/weapon --size 640 360 --fps 24 --frames 48 --blade --search-lag 4
```

Use `project/weapon` directly as the candidate if no beauty render exists. To compare the body and prop together, supply `project/figure` as the candidate mask and omit `--blade`. To exclude all extras use `--role body`. Full-frame comparison should come before a close crop.

## Timing and extraction

- `--source-start` and `--candidate-start` are frame indices on the common FPS grid. Their defaults are zero. They apply to both footage and the corresponding mask. A PNG folder begins at its first numbered PNG and must be contiguous. It supplies one image per comparison frame. A video is resampled by FFmpeg. Set `--frames` to the common duration. The tool rejects a missing frame instead of quietly stretching a shorter take.
- Both panels fit inside `--size W H` with aspect preserved and padding. Choose square-pixel footage, even dimensions and the intended aspect ratio. For fine tips work at native resolution, then downsample the preview. `--roi X Y W H` restricts both masks to the same fixed rectangle. Exclude unrelated moving scenery from this region.
- The default `white` mask uses luminance at least 128. `--source-mode dark` selects dark ink. `--source-mode alpha` selects alpha from transparent frames. `--source-mode key --source-key 00FF00 --source-threshold 40` rejects colors near green. `--source-mode plate --source-plate empty.png --source-threshold 24` compares with a still clean plate from a locked camera. Key and plate use the largest absolute channel difference on a 0 to 255 scale. Candidate controls have the `--candidate-` prefix.
- For hand tracing use `--source-mask outline.json`. Enter clockwise points at the comparison size with the same starting vertex on each key, and key through contact, roll, reversals and blur. Corresponding vertices interpolate linearly between keys. Use `"hold": true` before a hard cut or change in vertex count. An empty points array represents an invisible silhouette. End the track at or after the last requested frame.

```json
{
  "size": [640, 360],
  "keys": [
    {"f": 0, "points": [[180,238],[195,240],[260,104],[250,101]]},
    {"f": 1, "points": [[184,236],[198,237],[292,124],[285,119]]}
  ]
}
```

## Directed tracking and correction

For a generated combat study use the probes in the generated take. For another prop pass `--probes probes.json` to `trace.py` with a mapping such as `{"grip":{"part":"RightHand","offset":[0,0,0]},"tip":{"part":"RightHand","offset":[0,0,-3.5]}}`. Measure the actual local coordinates. Provide `r6offset` on each probe for the rigid palm. The default on an actor without probes describes a hand. It cannot infer the dimensions of a blade.

Mark observed points from the original footage at the comparison resolution and FPS. Use top-left pixel coordinates and zero-based frame numbers. For fitting, align the annotations to the project frame numbers first. Use `null` or omit a point when hidden. Never use an assumed invisible tip as a measured endpoint. Track the same geometric feature at every frame, especially through contact. Add `"cut":true` on a new shot. Sparse observations constrain only the recorded frames. Densely mark fast arcs to avoid jumps into and out of a corrected pose.

```json
{"size":[640,360],"fps":24,"frames":[
  {"f":0,"points":{"grip":[223.4,205.9],"tip":[296.1,118.2]}},
  {"f":1,"points":{"grip":[224.6,207.2],"tip":null}}
]}
```

```text
python scripts/trace.py project original-track --actor Kite --size 640 360
python scripts/shadow.py source.mp4 project/weapon before --source-mask traced --fps 24 --size 640 360 --source-points observed.json --candidate-points original-track/points.json --blade --edge-px 2 --search-lag 3
python scripts/trace.py project correction --actor Kite --fit observed.json --names grip tip --limit 14 --pin 0 23
python scripts/build.py correction/source.json revised --blocking
python scripts/trace.py revised revised-track --actor Kite --size 640 360
python scripts/render.py revised --matte Kite --role weapon --width 640 --samples 3 --folder weapon
```

Repeat the comparison with `revised/weapon` and `revised-track/points.json` into a fresh folder. Rerender the full actor as well. Check the shape and timing of the revised blade, elbow, negative space and foot support. Build the final scene from the corrected source when approved.

- `trace.py` projects the built take, including secondary movement and the sampled camera. Check `propEyeOcclusion` for frames where a box tagged `weapon` or `load` crosses a camera ray to `Eye1`, `Eye-1` or a custom extra with role `eye`. The test is per actor and conservative around bevels. These are geometric projections. They can include hidden points. The actor matte measures actual visibility. Hand-edited .blend changes require a fresh export of the corresponding data.
- `--fit` minimizes screen residuals by rotating a free arm or head about actual rig pivots. Choose `--limb Left`, `Right` or `Head`. R15 keeps a hinged elbow. R6 has only one rigid arm joint per side. Include the elbow or a point on a broad edge to constrain the fit. The solver limits local rotations to `--limit` degrees per axis and penalizes abrupt changes in correction. It resets across gaps and cuts. `--pin` protects selected frames. Explicit held poses share one correction. Keep stops pinned when already correct.
- `fit.json` compares errors. The output source stores rig-specific `corrections`, the measured camera and the original motion settings. To refit, use the original project again. Changing the rig, camera, timing or animation tier invalidates a fit. Use the original keys for two-hand grip IK, large changes or occluded spans. Review depth and collisions separately. There is no automatic pose extraction from raw footage.

## Silhouette Matching 2.0

Add `--motion-map` to compare the path between poses as well as visible coverage. Supply actual shot boundaries with `--cuts`. A weapon pass and a body pass often reveal different problems.

```text
python scripts/shadow.py reference.mp4 project/frames review --source-mask source-matte --candidate-mask project/weapon --size 640 360 --fps 24 --blade --motion-map --search-lag 2 --cuts 14 37 65
```

- Each `motion-*.png` covers one shot. Cyan counts source-only pixels, orange counts candidate-only pixels and violet counts different silhouette changes. The three panels share a square-root intensity scale within that shot. `summary.json` records the scale peak and the transition with the most mismatched pixels.
- `motionAgreement` counts pixels entering or leaving both masks in the same direction divided by all pixels changing in either mask. It is empty at cuts and on static pairs. A bright patch can reflect a camera or timing error. Inspect the actual footage before adjusting pose. Direction here describes changes in mask occupancy. It cannot resolve movement hidden inside the silhouette.
- Optional `--ignore-mask occluders` accepts a matching video, PNG sequence or polygon track starting at local comparison frame zero. Mark excluded foreground areas white and keep the rest black. Exclusions apply to both silhouettes. Temporal comparison uses only pixels visible at both instants. Omit occluded landmark observations separately.
- Use a fixed camera, identical frame times and isolated masks to compare two performances. Report agreement on protected frames separately from intentional choreography changes. For a footage match always return to the visible reference camera after the diagnostic pass.

## Read the results and revise

Watch `overlay.mp4`. Cyan covers source-only pixels, orange covers candidate-only pixels and white is shared. In `frames.csv` inspect intersection over union (IoU), missing and extra pixel counts, and signed candidate-minus-source center error. Positive X is right and positive Y is down. Blank metrics mean unavailable. Empty pairs are counted separately. One-sided visibility scores zero.

`--blade` estimates the long axis and maximum paired endpoint error of an elongated shape. The angle is undirected. It cannot distinguish a 180-degree tip reversal. Use annotated grip and tip points to resolve direction. Guard width and foreshortening can bias this estimate. `--search-lag N` tests timing offsets within N frames using aggregate overlap on a shared interior range. A best offset of +2 means source frame f resembles candidate f+2. Inspect against the two neighboring frames before changing timing. The tool leaves the original overlay unshifted.

The contour F-score complements area overlap, following the [DAVIS segmentation evaluation](https://www.cv-foundation.org/openaccess/content_cvpr_2016/papers/Perazzi_A_Benchmark_Dataset_CVPR_2016_paper.pdf). Here precision and recall compare four-neighbor inner edges within a circular tolerance of `--edge-px` pixels. Use 0 for strict contour comparison. A large tolerance can hide errors on a thin object. This implementation is a production check, not an official benchmark score.

Paired point tracks add signed heading, length, grip and tip errors. A square marks the grip and a circle marks the tip. Positive angle is clockwise on the screen. The heading is unavailable below two pixels of projected length. Travel and acceleration errors measure differences in first and second displacements in pixels per frame and per frame squared. `--cuts 24 52` or annotated cuts restart timing windows on local comparison frames. A shot too short for the lag window has no estimate. Check sample counts alongside the average, worst frame and 95th percentile. A high area score can conceal a reversed blade.

Use `summary.json` to find the worst frames. Fix timing and lens before the root, then shoulder, elbow, wrist, hilt and tip. Pin contacts and rerender both sides of each bad interval. Recheck the body after improving the weapon. Record the corrected overlap and remaining outliers. Reserve “pixel-exact” for identical nonempty masks at the stated resolution on every claimed frame. A matched test against a shifted copy validates the checker only. Keep all footage and masks in the local project.
