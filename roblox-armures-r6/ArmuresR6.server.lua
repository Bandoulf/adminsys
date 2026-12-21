--[[
	Armures R6 texturees - soudure automatique (genere par generer_lua.py)
	Armures disponibles : Crabe, Foret, Glace, Lave, Liche, Rose, Samourai, Scaphandre, Soleil, Tonnerre

	Installation :
	  1. Parametres du jeu > Avatar > Type d'avatar : R6.
	  2. Pour chaque armure : Importer 3D > sortie/<Nom>/Armure_<Nom>.fbx (unites : Studs).
	     Les textures sont integrees au FBX. Si une piece "..._Tex" arrive blanche,
	     importez sortie/<Nom>/textures/<Nom>_<Membre>.png et collez l'ID dans TextureID.
	  3. Dans ServerStorage, creez un dossier "Armures" et mettez-y les modeles importes,
	     renommes exactement comme leur armure (Glace, Lave, Crabe, ...).
	  4. Placez ce Script dans ServerScriptService.

	Choisir l'armure d'un joueur : joueur:SetAttribute("Armure", "Lave")
	(ou _G.EquiperArmure(joueur, "Lave")). "" ou "Aucune" retire l'armure.
	Si une armure apparait tournee de 180 degres, mettez ROTATE_180 = true.
]]

local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")

local ARMURE_PAR_DEFAUT = "Crabe"   -- armure donnee a tout le monde ("" pour aucune)
local ROTATE_180 = false
local RETIRER_ACCESSOIRES = true    -- chapeaux/cheveux traversent les casques

local ARMURES = {
	Crabe = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.4576, -0.0358), Size = Vector3.new(2.2422, 2.1453, 2.1014) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, -0.2049, -0.0763), Size = Vector3.new(2.5110, 3.0399, 1.7983) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.4668, 0.6150, 0.0000), Size = Vector3.new(2.4254, 3.2300, 1.6647) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.0800, 0.3600, 0.0000), Size = Vector3.new(1.6518, 2.7200, 1.6647) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.0000, -0.0075), Size = Vector3.new(1.2700, 2.0000, 1.2850) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.0000, -0.0075), Size = Vector3.new(1.2700, 2.0000, 1.2850) },
	},
	Foret = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.3947, -0.0266), Size = Vector3.new(2.1882, 2.2572, 1.6132) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, -0.2603, 0.0200), Size = Vector3.new(2.4396, 3.0431, 1.8600) },
		["Torso_Glow_Ambre"] = { Part = "Torso", Kind = "Glow", Offset = Vector3.new(-0.0000, 0.4700, -0.7080), Size = Vector3.new(0.1905, 0.2600, 0.1040), Color = Color3.fromRGB(255, 138, 28) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.1417, 0.0986, 0.0337), Size = Vector3.new(1.5635, 2.1971, 1.6243) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.1417, 0.0986, 0.0337), Size = Vector3.new(1.5635, 2.1971, 1.6243) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.0000, -0.0275), Size = Vector3.new(1.3000, 2.0000, 1.3550) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.0000, -0.0275), Size = Vector3.new(1.3000, 2.0000, 1.3550) },
	},
	Glace = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.3307, -0.0344), Size = Vector3.new(1.7092, 1.8415, 1.7311) },
		["Head_Glow_Gemme"] = { Part = "Head", Kind = "Glow", Offset = Vector3.new(-0.0000, 0.4800, -0.8045), Size = Vector3.new(0.1700, 0.2400, 0.0910), Color = Color3.fromRGB(58, 157, 255) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, -0.1150, 0.1080), Size = Vector3.new(2.8413, 2.8700, 2.2635) },
		["Torso_Glow_Gemme"] = { Part = "Torso", Kind = "Glow", Offset = Vector3.new(-0.0000, -0.0750, -0.7460), Size = Vector3.new(0.1700, 1.2500, 0.1280), Color = Color3.fromRGB(58, 157, 255) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.2427, 0.5700, 0.0000), Size = Vector3.new(1.8454, 3.1399, 1.3600) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.0350, 0.1000, 0.0000), Size = Vector3.new(1.4300, 2.2000, 1.3600) },
		["RightArm_Glow_Gemme"] = { Part = "Right Arm", Kind = "Glow", Offset = Vector3.new(0.7745, 0.7900, 0.0000), Size = Vector3.new(0.0910, 0.2400, 0.1700), Color = Color3.fromRGB(58, 157, 255) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.0000, 0.0000), Size = Vector3.new(1.2700, 2.0000, 1.2700) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.0000, 0.0000), Size = Vector3.new(1.2700, 2.0000, 1.2700) },
	},
	Lave = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.4298, -0.0303), Size = Vector3.new(2.7618, 2.0596, 1.5994) },
		["Head_Glow_Lave"] = { Part = "Head", Kind = "Glow", Offset = Vector3.new(-0.0000, -0.0700, -0.7500), Size = Vector3.new(0.7100, 0.4600, 0.0400), Color = Color3.fromRGB(255, 122, 18) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0067, -0.0218, -0.0159), Size = Vector3.new(2.5655, 2.2108, 1.4983) },
		["Torso_Glow_Lave"] = { Part = "Torso", Kind = "Glow", Offset = Vector3.new(-0.0000, -0.8500, -0.7700), Size = Vector3.new(0.0849, 0.0849, 0.0100), Color = Color3.fromRGB(255, 122, 18) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.0333, 0.1666, 0.0053), Size = Vector3.new(1.5452, 2.3332, 1.5105) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.0333, 0.1666, 0.0053), Size = Vector3.new(1.5452, 2.3332, 1.5105) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0406, 0.0000, -0.0689), Size = Vector3.new(1.4684, 2.0000, 1.5823) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(0.0406, 0.0000, -0.0689), Size = Vector3.new(1.4684, 2.0000, 1.5823) },
	},
	Liche = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.3359, 0.0142), Size = Vector3.new(1.6775, 2.0117, 1.5741) },
		["Head_Glow_Yeux"] = { Part = "Head", Kind = "Glow", Offset = Vector3.new(-0.0000, -0.0050, -0.7780), Size = Vector3.new(0.6800, 0.1700, 0.0120), Color = Color3.fromRGB(148, 64, 255) },
		["Head_Glow_Gemme"] = { Part = "Head", Kind = "Glow", Offset = Vector3.new(-0.0000, 0.5100, -0.7800), Size = Vector3.new(0.9400, 0.2800, 0.1000), Color = Color3.fromRGB(127, 34, 255) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, -0.2900, -0.0224), Size = Vector3.new(2.2800, 2.5800, 1.3452) },
		["Torso_Glow_Gemme"] = { Part = "Torso", Kind = "Glow", Offset = Vector3.new(-0.0000, -0.6200, -0.7090), Size = Vector3.new(1.1300, 0.3200, 0.1320), Color = Color3.fromRGB(127, 34, 255) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.3250, 0.4900, -0.0150), Size = Vector3.new(1.8900, 2.9800, 1.3100) },
		["LeftArm_Glow_Gemme"] = { Part = "Left Arm", Kind = "Glow", Offset = Vector3.new(-0.4200, 0.8300, -0.3300), Size = Vector3.new(0.7600, 0.2700, 0.8200), Color = Color3.fromRGB(127, 34, 255) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.3250, 0.4900, -0.0150), Size = Vector3.new(1.8900, 2.9800, 1.3100) },
		["RightArm_Glow_Gemme"] = { Part = "Right Arm", Kind = "Glow", Offset = Vector3.new(0.4200, 0.8300, -0.3300), Size = Vector3.new(0.7600, 0.2700, 0.8200), Color = Color3.fromRGB(127, 34, 255) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0400, 0.0000, -0.0200), Size = Vector3.new(1.2000, 2.0000, 1.3200) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(0.0400, 0.0000, -0.0200), Size = Vector3.new(1.2000, 2.0000, 1.3200) },
	},
	Rose = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.2564, 0.7115, 0.1069), Size = Vector3.new(2.3729, 2.6030, 1.8061) },
		["Head_Glow_Gemme"] = { Part = "Head", Kind = "Glow", Offset = Vector3.new(-0.0000, -0.1000, -0.1200), Size = Vector3.new(1.6800, 0.1000, 0.1000), Color = Color3.fromRGB(255, 77, 143) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0007, -0.1536, -0.0536), Size = Vector3.new(2.5749, 2.6071, 1.8368) },
		["Torso_Glow_Gemme"] = { Part = "Torso", Kind = "Glow", Offset = Vector3.new(-0.0000, 0.1625, -0.6910), Size = Vector3.new(0.1500, 1.3750, 0.0980), Color = Color3.fromRGB(255, 77, 143) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.0441, 0.2855, 0.0000), Size = Vector3.new(1.4268, 2.5711, 1.4400) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.0441, 0.2855, 0.0000), Size = Vector3.new(1.4268, 2.5711, 1.4400) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0650, 0.0000, 0.0000), Size = Vector3.new(1.1400, 2.0000, 1.2700) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(0.0650, 0.0000, 0.0000), Size = Vector3.new(1.1400, 2.0000, 1.2700) },
	},
	Samourai = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.6828, 0.0160), Size = Vector3.new(1.8840, 2.5956, 1.9320) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, -0.1632, -0.0296), Size = Vector3.new(2.5640, 2.4937, 1.6233) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.0510, 0.0975, 0.0000), Size = Vector3.new(1.3920, 2.1950, 1.5140) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.0510, 0.0975, 0.0000), Size = Vector3.new(1.3920, 2.1950, 1.5140) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0700, 0.0000, 0.0000), Size = Vector3.new(1.1500, 2.0000, 1.2900) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(0.0700, 0.0000, 0.0000), Size = Vector3.new(1.1500, 2.0000, 1.2900) },
	},
	Scaphandre = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.2250, -0.0916), Size = Vector3.new(1.8337, 1.5900, 1.7103) },
		["Head_Glow_Verre"] = { Part = "Head", Kind = "Glow", Offset = Vector3.new(-0.0000, 0.1200, -0.5026), Size = Vector3.new(1.7381, 0.6303, 0.8347), Color = Color3.fromRGB(20, 182, 124) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.3936, 0.1378), Size = Vector3.new(3.3200, 2.7873, 1.9657) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.0600, 0.1300, 0.0000), Size = Vector3.new(1.5800, 2.2600, 1.5200) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(0.0600, 0.1300, 0.0000), Size = Vector3.new(1.5800, 2.2600, 1.5200) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0500, 0.0000, -0.0800), Size = Vector3.new(1.1800, 2.0000, 1.4000) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(0.0500, 0.0000, -0.0800), Size = Vector3.new(1.1800, 2.0000, 1.4000) },
	},
	Soleil = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.4500, -0.1800), Size = Vector3.new(1.9600, 2.0600, 1.7600) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, -0.4428, -0.0378), Size = Vector3.new(2.4000, 3.0656, 1.4855) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.1000, 0.0000), Size = Vector3.new(1.4600, 2.2000, 1.4600) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.1000, 0.0000), Size = Vector3.new(1.4600, 2.2000, 1.4600) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0600, 0.0000, -0.0825), Size = Vector3.new(1.1800, 2.0000, 1.4650) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(0.0600, 0.0000, -0.0825), Size = Vector3.new(1.1800, 2.0000, 1.4650) },
	},
	Tonnerre = {
		["Head_Tex"] = { Part = "Head", Kind = "Texture", Offset = Vector3.new(-0.0000, 0.3206, -0.0125), Size = Vector3.new(3.2468, 1.8411, 1.5350) },
		["Head_Glow_Eclair"] = { Part = "Head", Kind = "Glow", Offset = Vector3.new(-0.0000, 0.0350, -0.5785), Size = Vector3.new(1.4040, 1.0300, 0.4270), Color = Color3.fromRGB(56, 214, 255) },
		["Torso_Tex"] = { Part = "Torso", Kind = "Texture", Offset = Vector3.new(-0.0000, -0.2404, -0.0035), Size = Vector3.new(2.2800, 2.5593, 1.3570) },
		["Torso_Glow_Eclair"] = { Part = "Torso", Kind = "Glow", Offset = Vector3.new(-0.0022, -0.1650, -0.0940), Size = Vector3.new(1.6476, 2.1500, 1.3120), Color = Color3.fromRGB(56, 214, 255) },
		["LeftArm_Tex"] = { Part = "Left Arm", Kind = "Texture", Offset = Vector3.new(0.0139, 0.2024, -0.0419), Size = Vector3.new(1.7551, 2.4048, 1.8457) },
		["LeftArm_Glow_Eclair"] = { Part = "Left Arm", Kind = "Glow", Offset = Vector3.new(-0.3860, -0.0800, -0.2960), Size = Vector3.new(0.3520, 0.2600, 0.5320), Color = Color3.fromRGB(56, 214, 255) },
		["RightArm_Tex"] = { Part = "Right Arm", Kind = "Texture", Offset = Vector3.new(-0.0139, 0.2024, -0.0419), Size = Vector3.new(1.7551, 2.4048, 1.8457) },
		["RightArm_Glow_Eclair"] = { Part = "Right Arm", Kind = "Glow", Offset = Vector3.new(0.3860, -0.0800, -0.2960), Size = Vector3.new(0.3520, 0.2600, 0.5320), Color = Color3.fromRGB(56, 214, 255) },
		["LeftLeg_Tex"] = { Part = "Left Leg", Kind = "Texture", Offset = Vector3.new(-0.0500, 0.0000, -0.0850), Size = Vector3.new(1.1600, 2.0000, 1.4300) },
		["LeftLeg_Glow_Eclair"] = { Part = "Left Leg", Kind = "Glow", Offset = Vector3.new(0.0000, -0.1800, -0.6590), Size = Vector3.new(0.1700, 0.2200, 0.0720), Color = Color3.fromRGB(56, 214, 255) },
		["RightLeg_Tex"] = { Part = "Right Leg", Kind = "Texture", Offset = Vector3.new(0.0500, 0.0000, -0.0850), Size = Vector3.new(1.1600, 2.0000, 1.4300) },
		["RightLeg_Glow_Eclair"] = { Part = "Right Leg", Kind = "Glow", Offset = Vector3.new(-0.0000, -0.1800, -0.6590), Size = Vector3.new(0.1700, 0.2200, 0.0720), Color = Color3.fromRGB(56, 214, 255) },
	},
}

local dossier = ServerStorage:WaitForChild("Armures")

local function trouverInfo(pieces, nom)
	if pieces[nom] then
		return pieces[nom]
	end
	for cle, info in pairs(pieces) do
		if string.sub(nom, 1, #cle) == cle then
			return info
		end
	end
	return nil
end

local function retirer(character)
	local ancienne = character:FindFirstChild("ArmureR6")
	if ancienne then
		ancienne:Destroy()
	end
end

local function equiper(character, nomArmure)
	retirer(character)
	if not nomArmure or nomArmure == "" or nomArmure == "Aucune" then
		return
	end
	local pieces = ARMURES[nomArmure]
	local modele = dossier:FindFirstChild(nomArmure)
	if not pieces or not modele then
		warn("[Armures] Armure introuvable : " .. tostring(nomArmure))
		return
	end
	local humanoid = character:WaitForChild("Humanoid")
	if humanoid.RigType ~= Enum.HumanoidRigType.R6 then
		warn("[Armures] Le personnage n'est pas en R6.")
		return
	end
	if RETIRER_ACCESSOIRES then
		for _, acc in ipairs(character:GetChildren()) do
			if acc:IsA("Accessory") then
				acc:Destroy()
			end
		end
	end

	local armure = Instance.new("Model")
	armure.Name = "ArmureR6"
	armure:SetAttribute("Nom", nomArmure)
	for _, source in ipairs(modele:GetDescendants()) do
		if source:IsA("MeshPart") then
			local info = trouverInfo(pieces, source.Name)
			local membre = info and character:FindFirstChild(info.Part)
			if info and membre then
				local p = source:Clone()
				p.Anchored = false
				p.CanCollide = false
				p.CanTouch = false
				p.CanQuery = false
				p.Massless = true
				p.CastShadow = true
				p.Size = info.Size
				if info.Kind == "Glow" then
					p.Material = Enum.Material.Neon
					p.Color = info.Color
				else
					p.Color = Color3.new(1, 1, 1)
					if not p:FindFirstChildOfClass("SurfaceAppearance") then
						p.Material = Enum.Material.SmoothPlastic
					end
				end
				local cf = membre.CFrame * CFrame.new(info.Offset)
				if ROTATE_180 then
					cf = cf * CFrame.Angles(0, math.pi, 0)
				end
				p.CFrame = cf
				local w = Instance.new("WeldConstraint")
				w.Part0 = membre
				w.Part1 = p
				w.Parent = p
				p.Parent = armure
			elseif not info then
				warn("[Armures] Piece inconnue ignoree : " .. source:GetFullName())
			end
		end
	end
	armure.Parent = character
end

local function nomPour(joueur)
	local n = joueur:GetAttribute("Armure")
	if n == nil then
		return ARMURE_PAR_DEFAUT
	end
	return n
end

local function surJoueur(joueur)
	joueur.CharacterAdded:Connect(function(character)
		task.wait()
		equiper(character, nomPour(joueur))
	end)
	joueur:GetAttributeChangedSignal("Armure"):Connect(function()
		if joueur.Character then
			equiper(joueur.Character, nomPour(joueur))
		end
	end)
	if joueur.Character then
		equiper(joueur.Character, nomPour(joueur))
	end
end

_G.EquiperArmure = function(joueur, nom)
	joueur:SetAttribute("Armure", nom)
end

Players.PlayerAdded:Connect(surJoueur)
for _, joueur in ipairs(Players:GetPlayers()) do
	surJoueur(joueur)
end
