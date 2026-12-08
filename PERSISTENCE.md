# Sauvegarde et non-régression

`rogminal/core/save.py` fournit `save_game(path, state, seed=None)` et
`load_game(path)`. Le client fournit `Engine.state()` à une décision
d'exploration. `Engine.state()` refuse les interfaces et combats suspendus :
une coroutine Python en cours n'est pas un format de sauvegarde.

L'option `--debug-all` utilise le sous-dossier `debug-all` du dossier de données,
y compris lorsque `ROGMINAL_DATA_DIR` est défini. Sauvegarde automatique, F5,
Continuer et réglages y restent isolés. La progression utilise les nouveaux
seuils d'XP croissants sans modifier le niveau ni l'expérience déjà enregistrés.

`visited_magic_floors` conserve les premières visites : reprendre une partie ou
revenir sur un étage découvert ne restaure pas le mana. À la migration, les
cartes découvertes et l'étage courant deviennent visités, sans modifier la
réserve existante. Le marqueur `_casino` des nouveaux lots reste dans leurs
effets intrinsèques après renforcement ou transfert de runes ; il n'est ni un
enchantement extractible ni un texte affiché. Il garantit le plafond de revente
et l'exclusion du recyclage après chargement.

`fragment_permanents_bought` compte les bonus permanents achetés chez
l'enchanteur. Le coût suivant vaut `5 + fragment_permanents_bought`, commun
à tous les fragments. Le compteur est enregistré avec le joueur. Une ancienne
sauvegarde sans compteur repart à 5 fragments ; ses bonus existants restent
acquis et ne sont pas recomptés rétroactivement. Les conversions multiples
incrémentent le compteur une fois par bonus, et non une fois par clic.

Le fichier est du JSON UTF-8 avec les marqueurs `format: rogminal-save` et
`version: 1`. Il contient le joueur entier, le village, les étages déjà créés,
la profondeur, les coordonnées, la seed et l'état complet du générateur
aléatoire. L'état privé du moteur (`rng_state`) est prioritaire sur celui du
processus ; une reprise avec `Engine.start(load_game(path))` poursuit donc les
mêmes tirages que la partie d'origine.

Les classes admises sont explicitement limitées à `Player`, `Character`,
`Floor`, `VillageFloor`, `Item`, `Consumable`, `Quest` et `Spell`. Les tuples,
ensembles, listes et dictionnaires ont des représentations typées. Les clés de
coordonnées et les clés entières gardent leur type. Les extensions publiques
du joueur, dont les sorts façonnés représentés par des dictionnaires, sont
conservées. Les attributs spéciaux et les noms qui remplaceraient une méthode
du domaine sont refusés. Aucun nom de module fourni par le fichier n'est
importé, aucun code n'est évalué et aucun constructeur générant du hasard n'est
exécuté pendant le chargement. Le format n'utilise pas pickle.

L'écriture crée un fichier temporaire dans le même dossier, vide les tampons
avec `fsync`, puis remplace la destination avec `os.replace`. En cas d'erreur
avant le remplacement, le précédent fichier reste intact et le temporaire est
nettoyé. Les versions inconnues, positions hors carte, données tronquées et
états aléatoires invalides produisent `SaveError`. Les erreurs disque produisent
`OSError`. Le hasard du processus n'est restauré qu'après validation complète.
Le format limite les fichiers à 64 Mio et les données imbriquées à 100 niveaux.
La version 1 n'a pas de migration depuis une autre version.

Le JSON est désormais compact, sans indentation ; les anciennes sauvegardes
indentées restent lisibles avec le même format version 1. Dans le client, une
partie inchangée n'est plus réécrite toutes les cinq secondes. Les actions du
moteur, la création de sorts, les fragments, les runes et les favoris signalent
les changements à sauvegarder. Un échec automatique attend cinq secondes avant
une nouvelle tentative ; F5 et la sortie de partie permettent de retenter
immédiatement. Aucun autosave périodique ne tourne sur l'écran titre.

Les étages enregistrent aussi `room_events` : positions, types, montants des
piles d'or, tirages de repérage des pièges, repérage acquis et états épuisés.
Les événements d'or gardent le type interne `purse` ; `pile` distingue `small`,
`medium` et `large`. Une ancienne bourse reçoit une taille sans changer son
montant ni son état ramassé.

`player.altar_offers` conserve les deux offres par profondeur. Les nouveaux
étages enregistrent `locked_rooms` (rectangle, porte, coffre et catégorie),
`key_gold_prepared` (placement d'or effectué une seule fois) et `exit_sign_pos`
(case réservée au panneau de sortie). Les anciennes salles à clé encore fermées
sont reconnues par leur géométrie quand ces champs manquent. Les coffres simples
de ces salles deviennent `locked` sans modifier le type de clé de leur porte.
Ces champs utilisent le format version 1 existant, sans réinitialiser la partie.

Les champs `lava_patches` et `lava_cells` conservent les zones dangereuses de
l'étage. Ils sont initialisés de façon déterministe pour les anciennes cartes.

`player.gold_spell_cd` mémorise la recharge commune de Toucher doré et Prospection.
Elle décroît uniquement à la première visite d'un étage inédit. Recharger la
sauvegarde ne la modifie pas ; l'absence du champ dans une ancienne sauvegarde
équivaut à une recharge terminée.
`blood` conserve au plus 64 traces par étage ; `bleeding_steps` suit les pas à
25 % de vie ou moins. `trap_room`, lorsqu'il existe, désigne la salle rare ; son
coffre et ses pièges utilisent les états persistants habituels.
Les brassards d'acier sauvegardés deviennent des cottes d'acier de mêmes
statistiques et bonus, y compris dans les stocks des marchands.
`room_bevels` décrit les angles des nouvelles salles. Une ancienne carte sans
événements reçoit ses objets une seule fois, à son prochain chargement dans
l'exploration, sans modifier sa géométrie ni le flux aléatoire de la partie.
Les événements déjà enregistrés ne sont jamais recréés ou réactivés.

À la reprise, les points d'interaction trop proches sont espacés de façon
déterministe. Les positions de PNJ, `npc_home`, les ensembles `seen_*` et les
coordonnées des donneurs de quêtes actives/terminées sont synchronisés. Une porte
déplacée sur le même mur conserve sa clé dans `locked_doors` et met à jour la
référence `locked_rooms[].door`. Les positions des escaliers, les récompenses
des salles à clé et la grille sont conservées. `actor_layout_signature` est un
cache de validation comprenant les positions et une empreinte compacte de grille ;
une ancienne signature déclenche simplement une nouvelle vérification.

`save_settings(path, settings, defaults=None)` et
`load_settings(path, defaults=None)` enregistrent les préférences séparément.
Les préférences absentes ou endommagées reviennent aux valeurs par défaut ;
les volumes, l'échelle et la vitesse d'animation sont bornés. Les valeurs par
défaut sont copiées à chaque chargement.

`ambience_intensity` règle les effets météo et les particules entre 0 et 1
(1 par défaut, paliers 0 / 0,5 / 1 dans les options). Les anciennes préférences
activent donc l'ambiance complète. Les particules et leurs horloges appartiennent
uniquement au rendu et ne sont pas stockées dans `save.json`.

Les tests s'exécutent sans pygame :

```powershell
python -m unittest discover -s tests -p test_persistence.py -v
python -m unittest discover -s tests -p test_rules.py -v
```

Les 14 tests de persistance couvrent les types du domaine et les champs
imbriqués, les fragments, invocations, quêtes, portes, les corruptions, un échec
du remplacement atomique, les options et la continuation déterministe d'un
moteur sauvegardé. Les 14 tests de règles vérifient la parité avec le monolithe
conservé sur les constantes, les pools, cinq générations déterministes, les
formules de dégâts, le scaling ennemi, le loot, les stocks et les prix. Ils
couvrent aussi les services du village, équipement, potions, fragments,
recyclage, caps du casino, récompenses de quête, magie et recharges. Un audit AST
vérifie l'absence d'appels `input`, `print`, `time.sleep`, `os.system` et d'import
pygame dans les règles.
