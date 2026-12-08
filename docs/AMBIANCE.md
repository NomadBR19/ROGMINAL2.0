# Ambiance visuelle — 1er octobre 2026

| Lieu | Effets |
| --- | --- |
| Village | Rayons dorés, pollen, feuilles tournoyantes, arbres et herbes au vent |
| Galeries gelées | Neige, cristaux animés, poudreuse ou éclats de glace sous les pas |
| Jardins enfouis | Pluie oblique, petits impacts, rides sur les mares et rivières |
| Ruines volcaniques | Lueur pulsée de lave, bouillonnements, braises et cendres |
| Ruines désertes | Rayons de lumière et poussières flottantes |
| Terre cuite / pierre | Poussières en suspension et torches avec braises |
| Cryptes d'ivoire | Neige fine, lumière pâle et cristaux animés |
| Jardins d'émeraude | Rayons, feuilles, pollen, végétation et reflets d'eau |

Les pas produisent des particules selon le décor traversé : poussière sur le
sol nu, gouttes dans l'eau, petits brins dans l'herbe, neige ou éclats de glace,
braises sur la lave. Une attente, une caméra déplacée ou un chargement de carte
ne produit pas de nouveaux pas. Les déplacements de plusieurs cases sont
traités comme des téléportations, sans traînée artificielle.

**Options → Ambiance visuelle** propose 100 %, 50 % et 0 %. À 0 %, les décors
restent affichés, immobiles ; météo, rayons et particules sont désactivés.
La préférence est sauvegardée séparément de la partie. **Vitesse animations**
agit sur ces effets et les oscillations des personnages, sans changer la durée
d'interpolation d'un déplacement ni les tours du jeu.

## Intégration

`rogminal/graphics/atmosphere.py` gère les effets en coordonnées de carte. Le
rendu passe par le même zoom au plus proche voisin que les tiles. Les arbres,
herbes, roseaux, buissons et cristaux utilisent leurs sprites natifs, déformés
par bandes avec une base fixe ; les variantes sont mises en cache.

Le terrain fixe reste en cache. Les effets apparaissent avant le brouillard,
dans la zone de carte uniquement. Les sources de particules et la météo sont
filtrées par visibilité. Le héros et le HUD restent au-dessus pour leur lisibilité.
Le hasard des particules est privé ; ni le joueur, ni l'étage, ni le générateur
de hasard du gameplay ne sont modifiés. Les particules sont éphémères, au plus
160, et effacées à chaque changement de carte. La météo analytique est limitée
à 260 éléments affichés (110 en mode réduit).

## Vérifications et aperçus

Les huit tests de `tests/test_atmosphere.py` couvrent les matériaux des pas,
l'immobilité, les téléportations, les transitions, les sources visibles, les
limites de particules, le hasard du gameplay, le brouillard, le cadrage, le zoom,
la vitesse et l'option via de vrais clics de souris. La suite complète compte
304 tests réussis.

Les rendus se régénèrent sans charger de sauvegarde :

```powershell
python tools/preview_ambience.py
# Aperçu GIF facultatif, avec Pillow installé :
python tools/preview_ambience.py --gif
```

Planche des quatre ambiances (`artifacts/ambience-preview.png`) ·
Aperçu animé (`artifacts/ambience-preview.gif`)

Benchmark SDL sans affichage, 120 images par scène, mêmes conditions locales
que le benchmark existant ; les chiffres sont des temps de rendu, pas des FPS
mesurés en jeu sur un écran :

| Scène complète | Avant (médiane) | Après (médiane) |
| --- | --- | --- |
| Village, zoom 8 | 1,810 ms | 2,269 ms |
| Village, zoom 16 | 0,982 ms | 1,324 ms |
| Village, zoom 32 | 0,855 ms | 1,089 ms |
| Donjon, zoom 8 | 1,331 ms | 1,650 ms |
| Donjon, zoom 16 | 0,921 ms | 1,025 ms |
| Donjon, zoom 32 | 0,831 ms | 0,883 ms |

Les quatre scènes supplémentaires de météo, carte entièrement découverte et
zoom 8, mesurent le monde seul : neige 1,479 ms, pluie 1,754 ms, lave 1,383 ms,
émeraude 1,998 ms en médiane. Rapports : `artifacts/ambience-before.json` et
`artifacts/ambience-after.json`. Ces mesures restent propres à la machine de test.
