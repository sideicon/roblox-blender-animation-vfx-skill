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
    onMarker = function(name, frame)
        print(name, frame)
    end,
})
-- Call stop() to cancel early.
-- For a cinematic, use local stop = clip.PlayCutscene() instead.
```

A move animates the chosen character on the client without taking the camera. It expects a standard {{RIG}} hierarchy with Motor6D or kinematic AnimationConstraint joints. Custom avatar proportions can shift contacts. Test a matching dummy and the actual avatar. Keep game rules, movement, replication and damage under your own server logic. A visual marker alone cannot authorize a hit.

The **Sequences** folder contains an editable KeyframeSequence for each actor. The included player reads the baked **Timeline** for synchronized poses, cuts and effects. Edits to a native sequence or the Blender file do not change that data. To revise both outputs together, edit the take and rebuild into a fresh folder. No asset is published automatically.
