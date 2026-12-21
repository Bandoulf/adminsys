# Musou R6 : Idle / Course / Combo / Ultime (Blender → Roblox)

Personnage Roblox **R6** animé façon *Dynasty Warriors* : poses exagérées, anticipations,
coups secs, follow-through, toupies, saut-écrasé et un **Musou** (charge → tornade ascendante → impact).

![aperçu](preview/musou_contact_sheet.jpg)

## Contenu

| Fichier | Rôle |
|---|---|
| `musou_r6.blend` | La scène complète : perso, rig, 4 actions, VFX, caméra de démo, rendu |
| `build_musou_r6.py` | Le script qui régénère **tout** le `.blend` et les exports |
| `roblox/R6_*.rbxmx` | Les 4 animations en **KeyframeSequence** Roblox (30 fps, avec marqueurs) |
| `roblox/MusouAnimController.client.lua` | Exemple Luau : idle/course auto, clic = combo, R = ultime |
| `fbx/R6_*.fbx` | Les mêmes animations en FBX (armature seule) : **alternative expérimentale** |
| `preview/musou_showcase.mp4` | Rendu de démo (Cycles, 640×360) |

## Les animations (actions Blender)

| Action | Images (30 fps) | Boucle | Priorité Roblox | Marqueurs |
|---|---|---|---|---|
| `R6_Idle` | 1–61 (2 s) | oui | Idle | – |
| `R6_Run` | 1–21 (0,67 s) | oui | Movement | – |
| `R6_Attack_Combo` | 1–70 (2,3 s) | non | Action | `Hit1` (8), `Hit2` (24), `Hit3` (47) |
| `R6_Ultimate_Musou` | 1–151 (5 s) | non | Action4 | `Charge` (30), `Rise` (48), `Apex` (92), `Impact` (101) |

* **Idle** : garde basse, épée tenue sur le côté, respiration ample et décalée entre torse, bras et tête.
* **Course** : buste penché à 30°, grandes foulées, contre-rotation épaules/hanches, rebond aérien, épée traînée en arrière.
* **Combo** : 1) grand revers horizontal avec fente ; 2) toupie à 360° en sautant ; 3) bond et coup écrasé au sol.
* **Ultime** : repli, explosion de puissance (tremblements), épée levée vers le ciel, **3 tours** de tornade en s'élevant, suspension à l'apex, plongeon, impact, pose de victoire, retour en garde.

Les actions démarrent et finissent sur la même garde, donc elles s'enchaînent proprement.
Dans le `.blend`, la timeline est une **démo** (pistes NLA) : Idle 1–120, Course 115–195, Combo 190–259, Ultime 259–409.
Pour éditer une action seule : sélectionne `R6_Character` → Action Editor → choisis l'action (ou Tab sur une piste NLA).

## VFX (dans le `.blend`)

Traînées d'épée générées à partir de la trajectoire réelle de la lame (visibles seulement quand la lame va vite),
aura de flammes, lueur de lame et lumière d'épée, cercle magique au sol, orbes qui convergent pendant la charge,
faisceau vers le ciel, tornade double couche, anneaux de vent, ondes de choc (×4), dôme, pilier de lumière, sol fissuré,
éclats d'impact, débris balistiques, poussière, braises, **images rémanentes** (afterimages), lignes de vitesse,
tremblements caméra et changement de couleur du ciel. Bloom dans le compositor (Glare / Fog Glow).

Tous les VFX sont pilotés par `Object > Viewport Display > Color` (RGB + alpha animés), donc faciles à retoucher.

> ⚠️ Les VFX Blender ne passent **pas** dans Roblox : seules les animations du rig s'importent.
> Côté jeu, il faut refaire les effets avec des `ParticleEmitter` / `Beam` / `Trail` déclenchés par les marqueurs.

## Ouvrir et faire le rendu

* Blender **4.4+** (testé en 5.3). Le fichier est réglé sur **Cycles**. **Eevee** marche aussi (matériaux VFX en *Blended*)
  et est bien plus rapide si tu as un GPU : `Render Properties > Render Engine`.
* Résolution 1920×1080 à 50 %, motion blur activé, AgX.

Régénérer depuis zéro (et refaire les exports Roblox / FBX) :
```bash
blender -b -P build_musou_r6.py
```

## Importer dans Roblox Studio (méthode .rbxmx, recommandée)

1. Dans Studio : `Avatar > Rig Builder > R6` (ou ton perso R6).
2. Clic droit sur le rig → **Insert from File…** → choisis `R6_Attack_Combo.rbxmx` (etc.).
3. Ouvre l'**Animation Editor** sur le rig une fois (ça crée le dossier `AnimSaves` dans le rig).
   Glisse le `KeyframeSequence` importé dans `AnimSaves`.
4. Animation Editor → `…` → **Load** → choisis l'animation → **Publish to Roblox** → récupère l'ID.
5. Colle les IDs dans `MusouAnimController.client.lua` (dans `StarterCharacterScripts`).

Le rig Blender a **exactement** les pivots des `Motor6D` R6 (`RootJoint`, `Neck`, `Right/Left Shoulder`, `Right/Left Hip`)
et les os portent les noms des parts. Le script reconstruit les CFrames Roblox de chaque image et les compare à Blender :
écart max mesuré **0,000001 stud**.

L'épée est tenue comme un `Tool` classique : lame vers l'avant quand le bras pend. Si ton épée Roblox est orientée
autrement, ajuste `Tool.Grip`.

## Retoucher

* Les poses sont lisibles dans le script (`anim_idle`, `anim_run`, `anim_attack`, `anim_ult`) :
  `RA(fwd, out, sweep)` = bras droit levé vers l'avant / écarté / balayé, `TT(lean, tilt, turn)` = torse.
  Les jambes sont exprimées par rapport à la verticale, et le contact au sol est calculé automatiquement.
* Les easings de frappe sont centralisés (`SNAP`, `DROP`, `POP`).
* Dans Blender, les courbes sont en Euler alignées sur les axes du perso (un canal = un axe), ce qui permet des
  toupies multi-tours sans retournements.
