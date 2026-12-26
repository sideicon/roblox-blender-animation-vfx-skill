-- Client-side playback. One instance owns the camera or a given rig at a time.
local Http = game:GetService("HttpService")
local Run = game:GetService("RunService")
local Content = game:GetService("ContentProvider")
local container = script.Parent
local chunks = container:WaitForChild("Timeline"):GetChildren()
table.sort(chunks, function(a,b) return a.Name < b.Name end)
local strings = {}
for i,v in ipairs(chunks) do strings[i] = v.Value end
local clip = Http:JSONDecode(table.concat(strings))
local Player = {Duration = #clip.frames / clip.fps, Rig = clip.rig}
local active = {}
local function cf(t) return CFrame.new(table.unpack(t)) end
local function vec(t) return Vector3.new(t[1],t[2],t[3]) end
local function blend(a,b,t)
    if t == 0 then return cf(a) end
    return cf(a):Lerp(cf(b),t)
end

local function part(parent, name, d, color)
    local p = Instance.new("Part")
    p.Name = name
    p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery = true, false, false, false
    p.Material = (d.glow or 0) > 0 and Enum.Material.Neon or Enum.Material.SmoothPlastic
    p.Color = Color3.fromHex(color or d.color)
    p.CastShadow = (d.glow or 0) == 0
    if d.shape == "ball" or d.shape=="fume" then p.Shape = Enum.PartType.Ball end
    if d.shape=="shaft" or d.shape=="dart" then p.Shape=Enum.PartType.Cylinder end
    if d.size then p.Size = vec(d.size) end
    p.Parent = parent
    return p
end

-- Model open arcs, helical windings and closed hoops with local neon segments.
local function curve(holder,d)
    if d.shape~="arc" and d.shape~="hoop" and d.shape~="spiral" then return end
    local lines={}
    local helix=d.shape=="spiral"
    local steps=helix and 31 or (d.shape=="hoop" and 28 or 16)
    local angle=math.pi*(helix and 4.25 or (d.shape=="arc" and 1.36 or 2))
    local function at(u)
        return Vector3.new(.5*math.cos(angle*u),.5*math.sin(angle*u),helix and u-.5 or 0)
    end
    for j=1,steps do
        local obj=part(holder,d.name,d)
        obj.Transparency=1
        local width=d.shape=="hoop" and .0144 or .026*math.sin(math.pi*(j-.5)/steps)^.67
        table.insert(lines,{p=obj,a=at((j-1)/steps),b=at(j/steps),w=width})
    end
    return lines
end

local function drawCurve(lines,m,size)
    for _,line in ipairs(lines) do
        local a,b=m*(line.a*size),m*(line.b*size)
        local dir=b-a
        local up=math.abs(dir.Unit.Y)>.99 and Vector3.xAxis or Vector3.yAxis
        line.p.CFrame=CFrame.lookAt((a+b)*.5,b,up)
        local w=math.max(.002,line.w*size.X)
        line.p.Size=Vector3.new(w,w,dir.Magnitude+w*.18)
        line.p.Transparency=0
    end
end

local function sounds(folder, actor, override)
    local ids = container:WaitForChild("AudioIds")
    local result, list = {}, {}
    local function add(name, frame)
        local field = ids:FindFirstChild(name)
        local raw = tostring((override and override[name]) or (field and field.Value) or "")
        local id = raw:match("^rbxassetid://(%d+)$") or raw:match("^(%d+)$")
        if not id or id == "0" then return false end
        local sound = Instance.new("Sound")
        sound.Name = name
        sound.SoundId = "rbxassetid://" .. id
        sound.Volume = 1
        sound.Parent = folder
        table.insert(result, {f=frame, sound=sound})
        table.insert(list,sound)
        return true
    end
    if not add("mix",0) then
        for _,cue in ipairs(clip.audio) do
            if not actor or not cue.actor or cue.actor == actor then add(cue.name,cue.f) end
        end
    end
    if #list > 0 then
        task.spawn(function() pcall(function() Content:PreloadAsync(list) end) end)
    elseif #clip.audio > 0 then
        warn("ClipAnimation: assign an authorized ID in AudioIds.mix or the individual cue fields to hear the WAVs.")
    end
    return result
end

local function rigJoints(character)
    local result = {}
    local root = character:FindFirstChild("HumanoidRootPart")
    assert(root, "Expected a HumanoidRootPart")
    for _,j in ipairs(character:GetDescendants()) do
        if (j:IsA("AnimationConstraint") or j:IsA("Motor6D")) and j.Part1 and j.Part0 then
            local n = j.Part1.Name
            if not result[n] or j:IsA("AnimationConstraint") then result[n]=j end
        end
    end
    local joints = {}
    for _,p in ipairs(clip.parts) do
        local j = result[p.name]
        assert(j and j.Part0.Name==p.parent, "Expected "..clip.rig.." joint driving "..p.name)
        joints[p.name] = {joint=j, basis=j.C0.Rotation, old=j.Transform}
    end
    return root,joints
end

local function play(character, options)
    assert(Run:IsClient(), "Use this visual player from a LocalScript")
    options = options or {}
    local move = character ~= nil
    local owner = options.actor or clip.actors[1].id
    local actor
    for _,a in ipairs(clip.actors) do if a.id==owner then actor=a end end
    assert(actor,"Unknown actor")
    local slot = character or "camera"
    if active[slot] then active[slot]() end
    local root,joints
    if move then root,joints = rigJoints(character) end
    local camera = workspace.CurrentCamera
    assert(move or camera, "Missing CurrentCamera")
    local pivot = move and (root.CFrame * cf(actor.origin):Inverse()) or options.pivot or CFrame.new(0,4096,0)
    local holder = Instance.new("Folder")
    holder.Name = clip.name.." (local)"
    holder.Parent = workspace
    local old, bodies, tracks, connections = {}, {}, {}, {}
    local grade,bloom
    local stopped = false
    local function stop()
        if stopped then return end
        stopped = true
        active[slot] = nil
        for _,c in ipairs(connections) do c:Disconnect() end
        holder:Destroy()
        if grade then grade:Destroy() end
        if bloom then bloom:Destroy() end
        if move then
            for _,j in pairs(joints) do
                if j.joint.Parent then j.joint.Transform = j.old end
            end
        elseif camera.Parent and old.cf then
            camera.CFrame, camera.Focus, camera.FieldOfView = old.cf,old.focus,old.fov
            camera.FieldOfViewMode, camera.CameraType = old.mode,old.kind
        end
    end
    active[slot]=stop
    local function safe(fn)
        return function()
            if stopped then return end
            local ok,err = pcall(fn)
            if not ok then stop() warn(err) end
        end
    end
    local function start()
        if not move then
            old = {kind=camera.CameraType,cf=camera.CFrame,focus=camera.Focus,fov=camera.FieldOfView,mode=camera.FieldOfViewMode}
            camera.CameraType = Enum.CameraType.Scriptable
            camera.FieldOfViewMode = Enum.FieldOfViewMode.Vertical
            if clip.accents and #clip.accents>0 then
                grade=Instance.new("ColorCorrectionEffect")
                grade.Name="Impact"
                grade.Parent=camera
                bloom=Instance.new("BloomEffect")
                bloom.Size,bloom.Intensity,bloom.Threshold=34,.42,.84
                bloom.Parent=camera
            end
            for _,d in ipairs(clip.stage) do
                local m=pivot * cf(d.cf)
                local lines=curve(holder,d)
                if lines then drawCurve(lines,m,vec(d.size))
                else part(holder,d.name,d).CFrame=m end
            end
            for _,a in ipairs(clip.actors) do
                local set = {pieces={},extras={}}
                bodies[a.id]=set
                local model=Instance.new("Model")
                model.Name,model.Parent=a.id,holder
                for _,p in ipairs(clip.parts) do
                    set.pieces[p.name]=part(model,p.name,p,a.palette[p.color])
                end
                for _,d in ipairs(a.extras) do
                    table.insert(set.extras,{p=part(model,d.name,d),joint=d.part,offset=cf(d.cf)})
                end
            end
        end
        for _,d in ipairs(clip.fx) do
            if not move or (d.owner==owner and not d.scenery) then
                local ob=part(holder,d.name,d)
                ob.Transparency=1
                local entry={p=ob,d=d,lines=curve(holder,d)}
                if d.light then
                    local light=Instance.new("PointLight")
                    light.Color=ob.Color
                    light.Range=6
                    light.Enabled=false
                    light.Parent=ob
                    entry.light=light
                end
                table.insert(tracks,entry)
            end
        end
        local cues = sounds(holder,move and owner or nil,options.audio)
        local started = os.clock()
        local function sample()
            local n = (os.clock()-started)*clip.fps
            local i = math.min(math.floor(n)+1,#clip.frames)
            local b = clip.frames[math.min(i+1,#clip.frames)]
            return n,clip.frames[i],b,math.min(1,n-i+1)
        end
        local function pose()
            if not character.Parent or not root.Parent then stop() return end
            local _,a,b,u=sample()
            local x,y=a.actors[owner],b.actors[owner]
            local delta=cf(actor.origin):Inverse()*blend(x.root,y.root,u)
            for _,p in ipairs(clip.parts) do
                local j=joints[p.name]
                local m=blend(x.pose[p.name],y.pose[p.name],u)
                if p.parent=="HumanoidRootPart" then m=delta*m end
                j.joint.Transform=j.basis:Inverse()*m*j.basis
            end
        end
        if move then
            pose()
            table.insert(connections, Run.PreSimulation:Connect(safe(pose)))
        end
        local notified,history = {},{}
        local function draw()
            local n,a,b,u=sample()
            if not move then
                if workspace.CurrentCamera~=camera then stop() return end
                local v=b.cut and 0 or u
                camera.CFrame=pivot*blend(a.cam,b.cam,v)
                camera.Focus=camera.CFrame*CFrame.new(0,0,-10)
                camera.FieldOfView=a.fov+(b.fov-a.fov)*v
                if grade then
                    local power=0
                    for _,f in ipairs(clip.accents) do
                        if n>=f then power=math.max(power,1-(n-f)/2) end
                    end
                    grade.Contrast=.6*power
                    grade.Saturation=-.94*power
                    grade.TintColor=Color3.new(1-power*.74,1-power*.17,1)
                end
                for id,set in pairs(bodies) do
                    local x,y=a.actors[id],b.actors[id]
                    local world={HumanoidRootPart=pivot*blend(x.root,y.root,u)}
                    local centers={HumanoidRootPart=Vector3.zero}
                    for _,p in ipairs(clip.parts) do
                        local c,j=vec(p.center),vec(p.joint)
                        centers[p.name]=c
                        world[p.name]=world[p.parent]*CFrame.new(j-centers[p.parent])
                            *blend(x.pose[p.name],y.pose[p.name],u)*CFrame.new(c-j)
                        set.pieces[p.name].CFrame=world[p.name]
                    end
                    for _,vfx in ipairs(set.extras) do vfx.p.CFrame=world[vfx.joint]*vfx.offset end
                end
            else
                local sampleFrame=math.floor(n)
                for name,j in pairs(joints) do
                    local h=history[name] or {}
                    history[name]=h
                    h[sampleFrame]=j.joint.Part1.CFrame
                end
            end
            local shifts={}
            for _,entry in ipairs(tracks) do
                local d,p=entry.d,entry.p
                local f=n-d.start
                if f<0 or f>=#d.keys then
                    p.Transparency=1
                    if entry.light then entry.light.Enabled=false end
                    if entry.showing and entry.lines then
                        for _,line in ipairs(entry.lines) do line.p.Transparency=1 end
                        entry.showing=false
                    end
                else
                    local i=math.floor(f)+1
                    local k,l=d.keys[i],d.keys[math.min(i+1,#d.keys)]
                    local base=pivot
                    if d.follow then
                        base=move and joints[d.follow].joint.Part1.CFrame or bodies[d.owner].pieces[d.follow].CFrame
                    elseif d.pair then
                        if not shifts[d.centerKey] then
                            local actual=Vector3.zero
                            for _,socket in ipairs(d.pair) do
                                local limb=move and joints[socket[1]].joint.Part1 or bodies[d.owner].pieces[socket[1]]
                                actual=actual+limb.CFrame:PointToWorldSpace(vec(socket[2]))*.5
                            end
                            local planned=vec(a.centers[d.centerKey]):Lerp(vec(b.centers[d.centerKey]),u)
                            shifts[d.centerKey]=actual-pivot:PointToWorldSpace(planned)
                        end
                        base=pivot+shifts[d.centerKey]
                    elseif move and d.release then
                        if not entry.base then
                            local r=d.release
                            local actual=joints[r.part].joint.Part1.CFrame:PointToWorldSpace(vec(r.offset))
                            entry.base=pivot+(actual-pivot:PointToWorldSpace(vec(r.origin)))
                        end
                        base=entry.base
                    end
                    p.CFrame=base*blend(k[1],l[1],u)
                    p.Size=vec(k[2]):Lerp(vec(l[2]),u)
                    if move and d.history then
                        local link=d.history
                        local h=history[link.part]
                        local frame=math.floor(n)-link.lag
                        if h[frame] and h[frame-1] then
                            local delta=vec(link.offset)
                            local y=link.edge and p.Size.X*5 or 0
                            local from=h[frame-1]:PointToWorldSpace(delta)+Vector3.new(0,y,0)
                            local to=h[frame]:PointToWorldSpace(delta)+Vector3.new(0,y,0)
                            local distance=(to-from).Magnitude
                            if distance>.001 then
                                local axis=math.abs((to-from).Unit.Y)>.99 and Vector3.xAxis or Vector3.yAxis
                                p.CFrame=CFrame.lookAt((from+to)*.5,to,axis)
                            else
                                p.CFrame=CFrame.new(to)
                            end
                            p.Size=Vector3.new(p.Size.X,p.Size.Y,distance+p.Size.X*.22)
                        end
                    end
                    if entry.light then
                        entry.light.Enabled=true
                        entry.light.Brightness=p.Size.X*2
                    end
                    if entry.lines then
                        drawCurve(entry.lines,p.CFrame,p.Size)
                        entry.showing=true
                        p.Transparency=1
                    else
                        if d.shape=="shaft" or d.shape=="dart" then
                            p.Size=Vector3.new(p.Size.Z,p.Size.Y,p.Size.X)
                            p.CFrame=p.CFrame*CFrame.Angles(0,math.pi*.5,0)
                        end
                        p.Transparency=0
                    end
                end
            end
            for _,cue in ipairs(cues) do
                if n>=cue.f and not cue.played and cue.sound.IsLoaded then
                    cue.played=true
                    local elapsed=(n-cue.f)/clip.fps
                    if elapsed<cue.sound.TimeLength then
                        cue.sound.TimePosition=elapsed
                        cue.sound:Play()
                    end
                end
            end
            for i,mark in ipairs(clip.marks) do
                if n>=mark.f and not notified[i] then
                    notified[i]=true
                    if options.onMarker then task.spawn(options.onMarker,mark.name,mark.f) end
                end
            end
            if n>=#clip.frames then stop() end
        end
        draw()
        if not stopped then
            table.insert(connections,Run.PreRender:Connect(safe(draw)))
            table.insert(connections,container.Destroying:Connect(stop))
        end
    end
    local ok,err=pcall(start)
    if not ok then stop() error(err) end
    return stop
end

function Player.PlayCutscene(options)
    return play(nil,options)
end

function Player.PlayMove(character,options)
    assert(character,"Pass a character to PlayMove")
    return play(character,options)
end

return Player
