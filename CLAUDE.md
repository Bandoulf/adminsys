# CLAUDE.md

## Contexte du projet

- Langue de travail : français.
- `roblox-armure-medievale-r6/` : première armure médiévale R6 (générateur Blender, FBX/OBJ, script Lua).
- `roblox-armures-r6/` : pipeline partagé des armures R6 texturées.
  - `lib/armure_lib.py` : framework (géométrie bmesh, shaders, bake, export FBX, rendus).
  - `armures/<nom>.py` : une définition par armure.
  - `build_armure.py <nom>` : construit une armure (`ARMURE_RENDER=0` pour sauter les rendus).
  - `generer_lua.py` : génère `ArmuresR6.server.lua` (équipement dans Roblox).
  - `galerie.py` : planche de prévisualisation.
  - `sortie/<Nom>/` : livrables (FBX, .blend, textures, aperçus).
- Conventions R6 : 1 unité Blender = 1 stud, Z vers le haut, le personnage regarde -Y.

---

# INSTRUCTIONS PERMANENTES — TEXTURING ROBLOX R6

Pour chaque nouvelle armure, je te fournirai deux images :

IMAGE 1 — CONCEPT ART
Référence principale pour la modélisation 3D, les proportions, les formes, les accessoires et les différentes vues du personnage.

IMAGE 2 — TEXTURE ATLAS
Référence principale pour les matériaux, les couleurs, les motifs, les ornements et le rendu des surfaces.

## 1. DIRECTION ARTISTIQUE

- Stylized Fantasy MMORPG premium.
- Low-to-mid poly optimisé pour Roblox.
- Textures hand-painted professionnelles.
- Couleurs riches et contrastées.
- Métaux avec reflets stylisés.
- Tissus avec plis et variations de couleurs.
- Ombres de contact et occlusion ambiante peintes.
- Arêtes éclaircies pour accentuer les volumes.
- Creux légèrement assombris.
- Détails lisibles même à distance.
- Aucun photoréalisme.
- Aucun rendu plastique générique.

## 2. UTILISATION DES TEXTURES

Tu dois exploiter réellement l'image de texturing fournie.

- Analyse et identifie chaque matériau de l'atlas.
- Découpe les différentes zones si nécessaire avec Python et Pillow.
- Réorganise les textures pour correspondre aux UV du modèle.
- Conserve les motifs originaux et leurs proportions.
- Adapte les textures aux différentes faces du mesh.
- Complète les surfaces manquantes en respectant la direction artistique.
- Utilise des textures personnalisées pour chaque équipement.
- Ne projette jamais l'image complète sur le personnage.
- Ne remplace jamais les textures détaillées par de simples couleurs unies.
- Ne considère jamais une image de référence comme une UV map directement exploitable sans vérification.

## 3. MODÉLISATION ET TEXTURING

Modélise en véritable géométrie 3D :
- Les épaulettes.
- Le casque et la capuche.
- Le plastron.
- Les brassards.
- Les bottes.
- Les ceintures.
- Les gemmes principales.
- Les ornements qui modifient la silhouette.

Utilise les textures pour :
- Les gravures.
- Les broderies.
- Les petits ornements.
- Les reflets stylisés.
- Les variations de matériaux.
- Les détails de surface.
- Les petites imperfections.

Évite les polygones inutiles lorsque le texturing permet d'obtenir le même résultat visuel.

## 4. UV MAPPING

- Réalise un véritable dépliage UV.
- Respecte les proportions des motifs.
- Évite les étirements et les déformations.
- Place les coutures dans les zones peu visibles.
- Maintiens une densité de texels cohérente.
- Prévois des marges suffisantes entre les îlots UV.
- Optimise l'espace disponible.
- Utilise la symétrie lorsque le design le permet.
- Privilégie un atlas partagé entre les équipements.

## 5. MATÉRIAUX

Crée selon les besoins :

- ColorMap / BaseColor.
- NormalMap.
- RoughnessMap.
- MetalnessMap.

Utilise SurfaceAppearance dans Roblox Studio lorsque pertinent.

Le métal doit avoir un aspect métallique, le tissu un aspect mat, le cuir un aspect légèrement satiné et les cristaux un aspect lumineux.

Conserve toujours le style hand-painted, même avec les matériaux PBR.

## 6. OPTIMISATION ROBLOX R6

- Respecte strictement les proportions R6 classiques.
- Sépare les équipements selon les six parties du corps.
- Préserve la mobilité des bras et des jambes.
- Évite les intersections pendant les animations.
- Privilégie des textures de 1024 × 1024.
- Utilise du 2048 × 2048 uniquement lorsque nécessaire et compatible avec le pipeline.
- Optimise les triangles, les matériaux et les appels de rendu.
- Assure une bonne lisibilité sur mobile.
- Aucune modification du rig R6 de base.

## 7. CONTRÔLE QUALITÉ OBLIGATOIRE

Avant de considérer une armure comme terminée :

- Compare le modèle avec le concept art.
- Vérifie les vues avant, arrière et latérales.
- Vérifie les UV et les raccords.
- Vérifie la fidélité des couleurs.
- Vérifie les textures de chaque équipement.
- Vérifie les proportions R6.
- Vérifie les animations si disponibles.
- Génère un rendu de prévisualisation.
- Corrige les différences importantes avant livraison.

Ne déclare jamais une vérification effectuée si tu ne l'as pas réellement réalisée.

## 8. LIVRABLES

Pour chaque armure, conserve si les outils disponibles le permettent :

- Le fichier Blender source.
- Le modèle FBX.
- Les textures PNG.
- L'atlas UV final.
- Les différentes maps PBR.
- Les rendus de prévisualisation.
- Le modèle prêt à intégrer dans Roblox Studio.

## RÈGLE PERMANENTE

La qualité du texturing est aussi importante que la modélisation.

Je veux des armures avec une véritable identité visuelle, des matériaux travaillés et des détails professionnels.

Applique automatiquement cette méthode à toutes les futures armures, indépendamment de leur thème ou de leurs couleurs.

Ne me demande pas de répéter ces instructions à chaque création.
