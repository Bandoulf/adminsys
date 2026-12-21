# Armure médiévale – Roblox R6 (Blender)

![Face](apercu_face.png) ![Dos](apercu_dos.png)

Armure complète de chevalier pour un personnage **R6** : heaume à plumet, plastron avec croix dorée,
ceinture, tassettes, cape, épaulières, brassards, gantelets, cuissards, genouillères, grèves et solerets.
Environ 13 800 triangles au total, 20 MeshParts (la limite Roblox est de 20 000 triangles par MeshPart).

## Fichiers

| Fichier | Rôle |
|---|---|
| `ArmureMedievaleR6.blend` | Scène Blender : collection `Armure_R6` (à exporter) + mannequin R6 de référence (non exporté) |
| `ArmureMedievaleR6.fbx` | Export prêt pour l'importeur 3D de Roblox Studio |
| `ArmureMedievaleR6.obj` / `.mtl` | Même chose au format OBJ |
| `ArmureR6.server.lua` | Script Roblox qui soude chaque pièce au bon membre |
| `generer_armure.py` | Script Blender qui regénère tout (modifiable) |

Les pièces s'appellent `<Membre>_<Matière>` : `Head_Steel`, `Torso_Cloth`, `LeftArm_Gold`, etc.
Chaque pièce a une seule matière ; la couleur et le `Material` Roblox (Metal, Leather, Fabric…)
sont appliqués par le script, donc aucune texture n'est nécessaire.

## Installation dans Roblox Studio

1. **Paramètres du jeu > Avatar** : type d'avatar **R6**.
2. **Importer 3D** (onglet Avatar ou Accueil) > `ArmureMedievaleR6.fbx`.
   Si l'importeur propose une unité, choisissez **Studs**. Le script corrige la taille de toute façon.
3. Renommez le modèle importé **`ArmureMedievale`** et mettez-le dans **ServerStorage**.
4. Créez un **Script** dans **ServerScriptService** et collez le contenu de `ArmureR6.server.lua`.
5. Lancez le jeu : chaque joueur R6 reçoit l'armure à l'apparition.

Options en haut du script :
- `ROTATE_180 = true` si l'armure apparaît tournée vers l'arrière (selon la version de l'importeur) ;
- `RETIRER_CHAPEAUX = false` pour garder les accessoires du joueur (ils risquent de traverser le casque).

## Modifier l'armure dans Blender

- Ouvrez le `.blend` et modifiez les objets de la collection `Armure_R6`, puis exportez la sélection en FBX
  (Forward `-Z`, Up `Y`).
- Ou modifiez `generer_armure.py` (couleurs dans `MATS`, formes dans les sections CASQUE / PLASTRON / BRAS / JAMBE),
  puis dans Blender : **Scripting > Ouvrir > Run Script**. En ligne de commande :
  `blender -b -P generer_armure.py -- dossier_de_sortie`.
  Le script regénère aussi `ArmureR6.server.lua` avec les bons décalages.
  Si vous modifiez le `.blend` à la main, relancez plutôt le script, car les décalages Lua dépendent de la boîte englobante de chaque pièce.

Repère : 1 unité Blender = 1 stud. Le personnage regarde vers −Y et son côté gauche est en +X.
