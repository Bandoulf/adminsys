# video2r6 : une vidéo de quelqu'un → une animation Roblox R6

```bash
pip install bpy mediapipe opencv-python numpy      # + ffmpeg installé
python video2r6.py ma_video.mp4 --name R6_MaDanse
```

Sorties dans `R6_MaDanse/` :

| Fichier | |
|---|---|
| `R6_MaDanse.rbxmx` | KeyframeSequence Roblox (1 keyframe par image à 30 fps), à insérer dans Studio |
| `R6_MaDanse.blend` | Le perso R6 + l'action, pour retoucher dans Blender |
| `R6_MaDanse_comparaison.mp4` | Vidéo d'origine avec le squelette détecté | rendu R6, avec le son |
| `R6_MaDanse_r6.mp4` | Le rendu R6 seul |
| `_work/` | Cache (images, points détectés) : relancer avec d'autres réglages ne refait pas la détection |

Le modèle MediaPipe (`pose_landmarker_heavy.task`, 30 Mo) est téléchargé automatiquement au premier lancement.

## Comment ça marche

1. **Détection** : MediaPipe Pose Landmarker trouve 33 points du corps en 3D sur chaque image.
2. **Nettoyage** :
   - l'inclinaison de la caméra est corrigée (en moyenne la personne est debout et de face) ;
   - les points mal vus sont comblés et lissés dans le temps.
3. **Calibrage** : la position moyenne des bras et des jambes devient la pose de repos du R6. Une personne qui
   a naturellement les bras un peu écartés donne donc un R6 bras le long du corps, et seuls les vrais gestes bougent.
4. **Conversion R6** :
   - torse : orientation épaules + hanches ;
   - tête : nez et oreilles ;
   - bras : épaule → poignet (et un peu le coude) ;
   - jambes : hanche → cheville, en revenant au repos si elles sortent du cadre ;
   - les pieds restent au sol automatiquement.
5. **Export** : mêmes pivots que les `Motor6D` R6 de Roblox. Les CFrames sont vérifiées image par image.

## Réglages

| Option | Effet |
|---|---|
| `--start 2.5 --end 12` | Garde seulement ce passage (en secondes). Par défaut : coupe auto sur la plus longue plage où le haut du corps est dans le cadre |
| `--exaggerate 1.3` | Amplifie tous les mouvements (style musou / cartoon) |
| `--smooth 1.5` | Lissage en images : 0.8 = nerveux, 3 = très doux |
| `--loop` | Raccorde la fin au début (emote en boucle) |
| `--mirror` | Vidéo filmée en miroir (caméra selfie) : inverse gauche/droite |
| `--no-calib` | Garde les angles bruts mesurés (pas de calibrage du repos) |
| `--sword` | Laisse l'épée dans la main droite |
| `--no-preview` | Pas de rendu vidéo (beaucoup plus rapide) |

## Limites

* Le R6 n'a **ni coudes ni genoux** : un bras plié devient un bras tendu qui pointe vers le poignet.
* Une seule caméra estime mal la **profondeur** (avant / arrière). Les gestes de face ou de côté passent mieux que vers la caméra.
* Pas de déplacement au sol (la personne qui avance devient un perso sur place). Roblox déplace le perso de toute façon.
* Vidéo idéale : caméra fixe, corps entier visible, une seule personne, bonne lumière.
