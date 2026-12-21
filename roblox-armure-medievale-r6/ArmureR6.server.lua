--[[
	Armure medievale R6 - soudure automatique (genere par generer_armure.py)

	Installation :
	  1. Studio > Avatar (ou Accueil) > Importer 3D > ArmureMedievaleR6.fbx
	     (unites du fichier : Studs). Le modele importe doit contenir
	     les MeshParts "Head_Steel", "Torso_Gold", etc.
	  2. Renommez le modele importe "ArmureMedievale" et placez-le dans ServerStorage.
	  3. Placez ce Script dans ServerScriptService.
	  4. Parametres du jeu > Avatar > Type d'avatar : R6.

	Si l'armure apparait tournee de 180 degres (casque a l'envers), mettez ROTATE_180 = true.
]]

local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")

local TEMPLATE_NAME = "ArmureMedievale"
local ROTATE_180 = false          -- mettre true si l'armure regarde vers l'arriere
local RETIRER_CHAPEAUX = true     -- retire chapeaux / cheveux qui traverseraient le casque

local STYLES = {
	Steel = { Color = Color3.fromRGB(163, 162, 165), Material = Enum.Material.Metal },
	Gold = { Color = Color3.fromRGB(239, 184, 56), Material = Enum.Material.Metal },
	Leather = { Color = Color3.fromRGB(105, 64, 40), Material = Enum.Material.Leather },
	Cloth = { Color = Color3.fromRGB(117, 0, 0), Material = Enum.Material.Fabric },
	Dark = { Color = Color3.fromRGB(17, 17, 17), Material = Enum.Material.SmoothPlastic },
}

-- Offset = centre de la piece par rapport au centre du membre (studs, repere Roblox)
local PIECES = {
	["Head_Steel"] = { Part = "Head", Style = "Steel", Offset = Vector3.new(-0.0000, 0.1650, 0.0000), Size = Vector3.new(1.4608, 1.4900, 1.4608) },
	["Head_Gold"] = { Part = "Head", Style = "Gold", Offset = Vector3.new(-0.0000, 0.2055, 0.0000), Size = Vector3.new(1.5700, 1.5890, 1.5700) },
	["Head_Cloth"] = { Part = "Head", Style = "Cloth", Offset = Vector3.new(-0.0000, 1.2231, 0.5312), Size = Vector3.new(0.1883, 0.9537, 1.2348) },
	["Head_Dark"] = { Part = "Head", Style = "Dark", Offset = Vector3.new(-0.0000, -0.1200, -0.5350), Size = Vector3.new(0.8400, 0.5200, 0.1700) },
	["Torso_Steel"] = { Part = "Torso", Style = "Steel", Offset = Vector3.new(-0.0000, -0.1808, -0.0851), Size = Vector3.new(2.1000, 2.6817, 1.5302) },
	["Torso_Gold"] = { Part = "Torso", Style = "Gold", Offset = Vector3.new(-0.0000, -0.0373, -0.0199), Size = Vector3.new(1.7900, 1.9953, 1.4898) },
	["Torso_Leather"] = { Part = "Torso", Style = "Leather", Offset = Vector3.new(-0.0000, 0.0100, -0.0400), Size = Vector3.new(2.1800, 2.0600, 1.4000) },
	["Torso_Cloth"] = { Part = "Torso", Style = "Cloth", Offset = Vector3.new(-0.0000, -0.8350, 0.9247), Size = Vector3.new(2.7000, 3.6300, 0.5694) },
	["LeftArm_Steel"] = { Part = "Left Arm", Style = "Steel", Offset = Vector3.new(-0.0037, 0.1378, 0.0000), Size = Vector3.new(1.7012, 2.4756, 1.6800) },
	["LeftArm_Gold"] = { Part = "Left Arm", Style = "Gold", Offset = Vector3.new(0.0000, 0.4916, 0.0000), Size = Vector3.new(1.7802, 1.8232, 1.7800) },
	["LeftArm_Leather"] = { Part = "Left Arm", Style = "Leather", Offset = Vector3.new(-0.0250, -0.7300, 0.0000), Size = Vector3.new(1.0700, 0.0600, 1.1600) },
	["RightArm_Steel"] = { Part = "Right Arm", Style = "Steel", Offset = Vector3.new(0.0037, 0.1378, 0.0000), Size = Vector3.new(1.7012, 2.4756, 1.6800) },
	["RightArm_Gold"] = { Part = "Right Arm", Style = "Gold", Offset = Vector3.new(-0.0000, 0.4916, 0.0000), Size = Vector3.new(1.7802, 1.8232, 1.7800) },
	["RightArm_Leather"] = { Part = "Right Arm", Style = "Leather", Offset = Vector3.new(0.0250, -0.7300, 0.0000), Size = Vector3.new(1.0700, 0.0600, 1.1600) },
	["LeftLeg_Steel"] = { Part = "Left Leg", Style = "Steel", Offset = Vector3.new(-0.0150, -0.0150, -0.1300), Size = Vector3.new(1.1100, 1.9700, 1.3800) },
	["LeftLeg_Gold"] = { Part = "Left Leg", Style = "Gold", Offset = Vector3.new(-0.1325, -0.1850, -0.3900), Size = Vector3.new(0.9550, 1.3900, 0.9400) },
	["LeftLeg_Leather"] = { Part = "Left Leg", Style = "Leather", Offset = Vector3.new(-0.0225, -0.0100, -0.0100), Size = Vector3.new(1.1150, 0.9800, 1.1600) },
	["RightLeg_Steel"] = { Part = "Right Leg", Style = "Steel", Offset = Vector3.new(0.0150, -0.0150, -0.1300), Size = Vector3.new(1.1100, 1.9700, 1.3800) },
	["RightLeg_Gold"] = { Part = "Right Leg", Style = "Gold", Offset = Vector3.new(0.1325, -0.1850, -0.3900), Size = Vector3.new(0.9550, 1.3900, 0.9400) },
	["RightLeg_Leather"] = { Part = "Right Leg", Style = "Leather", Offset = Vector3.new(0.0225, -0.0100, -0.0100), Size = Vector3.new(1.1150, 0.9800, 1.1600) },
}

local template = ServerStorage:WaitForChild(TEMPLATE_NAME)

local function trouverInfo(nom)
	if PIECES[nom] then
		return PIECES[nom]
	end
	for cle, info in pairs(PIECES) do
		if string.sub(nom, 1, #cle) == cle then
			return info
		end
	end
	return nil
end

local function equiper(character)
	local humanoid = character:WaitForChild("Humanoid")
	if humanoid.RigType ~= Enum.HumanoidRigType.R6 then
		warn("[Armure] Ce personnage n'est pas en R6, armure ignoree.")
		return
	end
	local ancienne = character:FindFirstChild("ArmureMedievale")
	if ancienne then
		ancienne:Destroy()
	end
	if RETIRER_CHAPEAUX then
		for _, acc in ipairs(character:GetChildren()) do
			if acc:IsA("Accessory") then
				acc:Destroy()
			end
		end
	end

	local armure = Instance.new("Model")
	armure.Name = "ArmureMedievale"

	for _, source in ipairs(template:GetDescendants()) do
		if source:IsA("MeshPart") then
			local info = trouverInfo(source.Name)
			local membre = info and character:WaitForChild(info.Part, 5)
			if info and membre then
				local piece = source:Clone()
				piece.Anchored = false
				piece.CanCollide = false
				piece.CanTouch = false
				piece.CanQuery = false
				piece.Massless = true
				piece.Size = info.Size
				local style = STYLES[info.Style]
				piece.Color = style.Color
				piece.Material = style.Material

				local cf = membre.CFrame * CFrame.new(info.Offset)
				if ROTATE_180 then
					cf = cf * CFrame.Angles(0, math.pi, 0)
				end
				piece.CFrame = cf

				local soudure = Instance.new("WeldConstraint")
				soudure.Part0 = membre
				soudure.Part1 = piece
				soudure.Parent = piece
				piece.Parent = armure
			elseif not info then
				warn("[Armure] Piece inconnue ignoree : " .. source.Name)
			end
		end
	end

	armure.Parent = character
end

local function surJoueur(joueur)
	joueur.CharacterAdded:Connect(function(character)
		task.wait() -- laisse le personnage finir de se charger
		equiper(character)
	end)
	if joueur.Character then
		equiper(joueur.Character)
	end
end

Players.PlayerAdded:Connect(surJoueur)
for _, joueur in ipairs(Players:GetPlayers()) do
	surJoueur(joueur)
end
