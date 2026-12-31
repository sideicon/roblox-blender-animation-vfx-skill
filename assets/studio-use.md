# Playing the {{RIG}} take

Open `Preview.rbxlx` in Roblox Studio and press **Play**. The preview runs locally once after the character loads. The standalone place has an isolated spawn platform. The cutscene uses a temporary stage high above it. The camera and temporary geometry are restored or removed at the end.

To use this in an existing project, insert `ClipAnimation.rbxmx` under **StarterPlayer → StarterPlayerScripts** in Edit mode. The place already contains this folder, so only insert it once. Set **ClipAnimation → Autoplay** to false for manual playback.

## Sound

The video includes the full mix. Studio needs permission to play the audio. Import `../audio/mix.wav` through Asset Manager, grant the target experience access, and enter the approved numeric asset ID in **ClipAnimation → AudioIds → mix → Value** before pressing Play. For per-cue control, leave mix empty and fill the corresponding named values using the individual WAVs. A full mix takes precedence. Missing IDs leave the corresponding sounds silent. See [Roblox audio assets](https://create.roblox.com/docs/audio/assets).

## Calling the move

Place a LocalScript **alongside** ClipAnimation under StarterPlayerScripts. Pick one call at a time. For a move, use a matching {{RIG}} character and wait until the character's joints exist.

```lua
local user = game:GetService("Players").LocalPlayer
local clip = require(script.Parent:WaitForChild("ClipAnimation"):WaitForChild("Player"))
local character = user.Character or user.CharacterAdded:Wait()
character:WaitForChild("HumanoidRootPart")
local stop = clip.PlayMove(character, {
    actor = {{ACTOR}},
    quality = "auto",
    fadeIn = 0.12,
    onMarker = function(name, frame)
        print(name, frame)
    end,
})
-- Call stop() to cancel early.
-- For a cinematic, use local stop = clip.PlayCutscene() instead.
```

## Quality and switching

Use `quality = "mobile"`, `"balanced"`, `"full"` or `"auto"` on either playback method. For a settings menu, omit the call-specific quality and run `clip.SetQuality("mobile")` locally. This applies to current and future calls without their own override. Use `clip.SetQuality(nil)` to clear the preference. A mobile or balanced export caps the available effects. Auto adjusts for update rate and move distance. Inspect the adjacent `../budget.json` to see the expected active effect counts.

For an existing TextButton, call `local unbind = clip.BindQualityButton(button)` once in your local menu. Activating the button cycles through Auto and the available fixed profiles. Omit `quality` in the move call so the menu takes effect. Use `unbind()` to disconnect and restore the original label before removing the menu.

An idle, guard, walk or run marked as a loop repeats by default as a move. Call `stop()` or pass `loop = false` for a single cycle. Cutscenes play once unless `loop = true`. `fadeIn` is the blend time in seconds when handing a rig to the next move. Use zero for frame-accurate starts. Weapon and shield pieces follow their named joints by default. Set `moveProp` to false on an extra to exclude it from the move or true to equip another kind of prop. Pass `props = false` to keep an existing weapon instead.

For a `blade` layer the player uses two local attachments on the animated limb and a native Trail. The attachments span the authored cutting edge. Inspect the first contact and the fastest turn on the actual avatar. Move playback with `props = false` skips these added attachments too. For a different weapon, match its endpoints in the take and rebuild. A shield ring moves with the guard while released sparks continue away from the contact point. The adjacent `contacts.json` is an offline review file. It has no role in gameplay damage.

A move animates the chosen character on the client without taking the camera. It expects a standard {{RIG}} hierarchy with Motor6D or kinematic AnimationConstraint joints. Custom avatar proportions can shift contacts. Test a matching dummy and the actual avatar. Keep game rules, movement, replication and damage under your own server logic. A visual marker alone cannot authorize a hit.

The **Sequences** folder contains an editable KeyframeSequence for each actor. The included player reads the baked **Timeline** for synchronized poses, cuts and effects. Edits to a native sequence or the Blender file do not change that data. To revise both outputs together, edit the take and rebuild into a fresh folder. No asset is published automatically.
