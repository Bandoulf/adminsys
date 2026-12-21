"""Assemble sortie/*/data.json en un seul script Roblox : ArmuresR6.server.lua"""
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def v3(t):
    return "Vector3.new(%.4f, %.4f, %.4f)" % tuple(t)


blocs = []
noms = []
for path in sorted(glob.glob(os.path.join(HERE, "sortie", "*", "data.json"))):
    d = json.load(open(path, encoding="utf-8"))
    noms.append(d["nom"])
    lignes = []
    for n, p in d["pieces"].items():
        extra = ""
        if p["Kind"] == "Glow":
            extra = ", Color = Color3.fromRGB(%d, %d, %d)" % tuple(p["Color"])
        lignes.append(f'\t\t["{n}"] = {{ Part = "{p["Part"]}", Kind = "{p["Kind"]}", '
                      f'Offset = {v3(p["Offset"])}, Size = {v3(p["Size"])}{extra} }},')
    blocs.append(f'\t{d["nom"]} = {{\n' + "\n".join(lignes) + "\n\t},")

lua = '''--[[
	Armures R6 texturees - soudure automatique (genere par generer_lua.py)
	Armures disponibles : %s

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

local ARMURE_PAR_DEFAUT = "%s"   -- armure donnee a tout le monde ("" pour aucune)
local ROTATE_180 = false
local RETIRER_ACCESSOIRES = true    -- chapeaux/cheveux traversent les casques

local ARMURES = {
%s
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
''' % (", ".join(noms), noms[0] if noms else "", "\n".join(blocs))

with open(os.path.join(HERE, "ArmuresR6.server.lua"), "w", encoding="utf-8") as f:
    f.write(lua)
print("Armures :", ", ".join(noms))
