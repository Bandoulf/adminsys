# 10 armures R6 texturées pour Roblox (Blender)

![Galerie](galerie.png)

Crabe, Forêt, Glace, Lave, Liche, Rose, Samouraï, Scaphandre, Soleil et Tonnerre.
Chaque armure couvre la tête, le torse, les deux bras et les deux jambes d'un personnage **R6**.
Elle compte entre 13 000 et 26 000 triangles, et chaque pièce reste sous la limite Roblox de 20 000 triangles par MeshPart.

## Contenu de `sortie/<Nom>/`

| Fichier | Rôle |
|---|---|
| `Armure_<Nom>.fbx` | Modèle pour Roblox Studio, **textures intégrées** |
| `textures/<Nom>_<Membre>.png` | Textures cuites : une par membre, 1024 px (tête, torse) ou 512 px (bras, jambes) |
| `Armure_<Nom>.blend` | Scène Blender (textures empaquetées) + mannequin R6 de référence |
| `apercu_face.png`, `apercu_dos.png` | Rendus d'aperçu |
| `data.json` | Décalages et tailles utilisés par le script Lua |

Pièces : `<Membre>_Tex` (texturée), et `<Membre>_Glow_<x>` pour les parties lumineuses (gemmes, yeux, lave).
Le script donne le matériau Neon et la couleur à ces parties lumineuses.

## Installation dans Roblox Studio

1. **Paramètres du jeu > Avatar** : type d'avatar **R6**.
2. Pour chaque armure : **Importer 3D** > `sortie/<Nom>/Armure_<Nom>.fbx` (unité du fichier : **Studs**).
3. Dans **ServerStorage**, créez un dossier **`Armures`**. Mettez-y les modèles importés, renommés exactement
   `Crabe`, `Foret`, `Glace`, `Lave`, `Liche`, `Rose`, `Samourai`, `Scaphandre`, `Soleil`, `Tonnerre`.
4. Créez un **Script** dans **ServerScriptService** avec le contenu de `ArmuresR6.server.lua`.
5. Choisir l'armure d'un joueur : `joueur:SetAttribute("Armure", "Lave")`, ou `_G.EquiperArmure(joueur, "Lave")`.
   `ARMURE_PAR_DEFAUT` en haut du script fixe l'armure donnée à tout le monde (mettre `""` pour aucune).

Si une pièce `..._Tex` arrive blanche, c'est que l'importeur n'a pas pris la texture intégrée. Importez le PNG
correspondant de `textures/` (Gestionnaire d'éléments), puis collez son ID dans la propriété `TextureID` de la pièce.
Si une armure apparaît tournée de 180°, mettez `ROTATE_180 = true` dans le script.

## Modifier ou regénérer

Il faut Blender 4.2 ou plus récent (ou le module Python `bpy`).

```
blender -b -P build_armure.py -- glace      # une armure -> sortie/Glace/
python generer_lua.py                       # regénère ArmuresR6.server.lua
python galerie.py                           # regénère galerie.png (Pillow)
```

- `lib/armure_lib.py` : outils de modélisation (bandes en chevron autour des membres, plaques découpées,
  gemmes, cristaux, feuilles, rochers, tubes…), matériaux procéduraux, dépliage UV, cuisson, export.
- `armures/<nom>.py` : une armure par fichier. Les couleurs sont en hex dans les `A.style(...)` en haut de chaque fichier.

Repère : 1 unité Blender = 1 stud, le personnage regarde vers −Y et son côté gauche est en +X.
