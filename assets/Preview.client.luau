local folder = script.Parent
local user = game:GetService("Players").LocalPlayer
if not game:IsLoaded() then game.Loaded:Wait() end
local player = require(folder:WaitForChild("Player"))
if not user.Character then user.CharacterAdded:Wait() end
while not workspace.CurrentCamera do workspace:GetPropertyChangedSignal("CurrentCamera"):Wait() end
if folder:WaitForChild("Autoplay").Value then
    task.wait(0.4)
    player.PlayCutscene()
end
