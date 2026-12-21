-- Exemple (LocalScript dans StarterCharacterScripts, perso R6)
-- 1) Publie chaque KeyframeSequence (Animation Editor > Publish to Roblox)
-- 2) Colle les IDs ci-dessous
local IDS = {
	Idle     = "rbxassetid://0", -- R6_Idle
	Run      = "rbxassetid://0", -- R6_Run
	Attack   = "rbxassetid://0", -- R6_Attack_Combo
	Ultimate = "rbxassetid://0", -- R6_Ultimate_Musou
}

local UIS = game:GetService("UserInputService")
local character = script.Parent
local humanoid = character:WaitForChild("Humanoid")
local animator = humanoid:WaitForChild("Animator")

local function load(id, priority, looped)
	local a = Instance.new("Animation")
	a.AnimationId = id
	local t = animator:LoadAnimation(a)
	t.Priority = priority
	t.Looped = looped
	return t
end

local tracks = {
	Idle = load(IDS.Idle, Enum.AnimationPriority.Idle, true),
	Run = load(IDS.Run, Enum.AnimationPriority.Movement, true),
	Attack = load(IDS.Attack, Enum.AnimationPriority.Action, false),
	Ultimate = load(IDS.Ultimate, Enum.AnimationPriority.Action4, false),
}

-- idle <-> course selon la vitesse
tracks.Idle:Play(0.2)
humanoid.Running:Connect(function(speed)
	if speed > 2 then
		if not tracks.Run.IsPlaying then tracks.Run:Play(0.15) end
		tracks.Run:AdjustSpeed(math.clamp(speed / 16, 0.8, 1.6))
	elseif tracks.Run.IsPlaying then
		tracks.Run:Stop(0.2)
	end
end)

-- Les marqueurs sont dans les animations : Hit1 / Hit2 / Hit3, puis Charge / Rise / Apex / Impact
for _, name in ipairs({ "Hit1", "Hit2", "Hit3" }) do
	tracks.Attack:GetMarkerReachedSignal(name):Connect(function()
		print("degats", name) -- -> RemoteEvent vers le serveur, hitbox, VFX Roblox...
	end)
end
tracks.Ultimate:GetMarkerReachedSignal("Impact"):Connect(function()
	print("MUSOU IMPACT") -- onde de choc, camera shake, etc.
end)

UIS.InputBegan:Connect(function(input, gpe)
	if gpe then return end
	if input.UserInputType == Enum.UserInputType.MouseButton1 and not tracks.Attack.IsPlaying then
		tracks.Attack:Play(0.05)
	elseif input.KeyCode == Enum.KeyCode.R and not tracks.Ultimate.IsPlaying then
		tracks.Ultimate:Play(0.05)
	end
end)
