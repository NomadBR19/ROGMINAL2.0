# Fluidité et corrections — 30 septembre 2026

Le profilage du client a identifié du travail répété dans le rendu des textes,
le brouillard, les grilles et les inventaires. L'écriture JSON indentée causait
aussi des pauses ponctuelles, croissantes avec le nombre d'étages conservés.

## Mesures locales

Python 3.11.9, pygame-ce, Windows, pilotes SDL `dummy`, fenêtre logique 640 × 360
agrandie à 1280 × 720. Chaque scène est préchauffée pendant 12 images, puis
mesurée sur 300 images. Les sauvegardes utilisent la médiane de cinq écritures.
Le script emploie la seed 42 et un dossier temporaire, sans les données du joueur.

| Opération | Avant, médiane | Après, médiane |
| --- | ---: | ---: |
| Village, zoom 8 | 3,062 ms | 1,709 ms |
| Village, zoom 16 | 2,142 ms | 0,933 ms |
| Village, zoom 32 | 2,100 ms | 0,828 ms |
| Donjon, zoom 8 | 3,286 ms | 1,148 ms |
| Donjon, zoom 16 | 2,276 ms | 0,737 ms |
| Donjon, zoom 32 | 2,082 ms | 0,744 ms |
| Sac de 1 800 objets | 6,362 ms | 1,754 ms |
| Sauvegarde, 1 étage | 26,755 ms | 12,788 ms |
| Sauvegarde, 10 étages | 65,327 ms | 26,755 ms |
| Sauvegarde, 30 étages | 147,628 ms | 57,315 ms |

La sauvegarde à 30 étages passe de 4 201 447 à 688 779 octets, avec les mêmes
données. Les rapports JSON locaux sont dans `artifacts/performance-before.json`
et `artifacts/performance-after.json`.

Ces durées mesurent le travail du client sans l'attente de la limite à 60 images
par seconde. Elles ne sont pas une mesure des FPS sur un écran réel. Les scènes
mesurées sont stables : les changements d'étage, le premier rendu, les effets de
combat et les déplacements demandent aussi du travail. Les sauvegardes restent
synchrones et peuvent encore produire une courte pause sur une longue partie
ou un disque lent.

## Changements

- Cache des textes déjà rendus et tronqués, limité à 512 entrées ; cache des
  panneaux translucides limité à 64 tailles.
- Réutilisation des surfaces d'agrandissement de la fenêtre et du zoom.
- Comparaison rapide des lignes de carte avant toute reconstruction du terrain.
  Les modifications en place de la grille et l'ouverture des portes restent
  détectées. Les murs autour des portes gardent leur apparence.
- Brouillard conservé dans une surface de carte, reconstruit lorsque les cases
  visibles ou découvertes changent. Le village réutilise son ensemble de cases.
- Suppression du calcul des prix de tout le sac à chaque image. La vente calcule
  le prix de l'objet sélectionné ; les règles économiques restent identiques.
- JSON compact, compatible avec les sauvegardes existantes et toujours écrit
  par remplacement atomique avec `fsync`.
- Sauvegarde périodique uniquement après un changement ; en cas d'échec, délai
  de cinq secondes entre les tentatives automatiques. F5 et la sortie permettent
  une nouvelle tentative immédiate. Le titre ne réécrit plus une ancienne session.
- Relâchement de la caméra lors de la perte de focus ou d'un relâchement du clic
  droit dans un menu : le déplacement ne reste plus accroché à la souris.

## Vérifications

`tests/test_performance.py` ajoute 12 tests comportementaux : sauvegardes après
actions, atelier et favoris, reprise après erreur, protection du fichier
précédent, absence de réécriture inactive, caméra, gros sac, invalidation et
limites des caches, équivalence du brouillard pixel par pixel et redimensionnement.
Les tests n'imposent pas de seuil de temps dépendant de la machine.

La sauvegarde existante a également été chargée, affichée et réenregistrée dans
un dossier temporaire, puis relue ; le fichier d'origine est resté identique.

```powershell
python -m unittest discover -s tests -q
python tools/benchmark_performance.py --output artifacts/performance.json
python main.py --headless --play --seed 42 --frames 30 --screenshot artifacts/performance-village.png
```
