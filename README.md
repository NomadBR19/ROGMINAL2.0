# ROGMINAL

Roguelike RPG en français, en Python et pygame-ce : donjon procédural, village,
combats au tour par tour, équipement, quêtes et magie dans une fenêtre pixel-art.
Le donjon conserve sa logique de grille ; les animations ne font pas avancer les
tours. La carte occupe l'essentiel de l'écran, avec un HUD compact, un zoom fluide
et une caméra libre au clic droit. Une police classique garde les informations lisibles ; DungeonFont est
réservée au logo.

## Lancer le jeu

**Sous Windows, décompressez l’archive du projet et double-cliquez sur
`Jouer.cmd`.** Il faut Python 3.11 ou plus récent et une connexion Internet au
premier lancement. Le script installe les dépendances dans
`build/launcher-venv/`, sans exécutable précompilé ni installation globale.
Il utilise la même sauvegarde que le lancement manuel depuis les sources.

Pour essayer le jeu avec une sauvegarde séparée, lancez depuis PowerShell :

```powershell
$env:ROGMINAL_DATA_DIR = Join-Path $env:TEMP ('ROGMINAL-test-' + [guid]::NewGuid().ToString('N'))
.\Jouer.cmd
Remove-Item Env:ROGMINAL_DATA_DIR
```

Lancement manuel depuis le dossier du projet :

```powershell
python -m pip install -r requirements.txt
python main.py
```

Pour commencer directement une partie de test avec tous les sorts et une unité
par variante visuelle d'objet :

```powershell
.\dist\ROGMINAL.exe --debug-all
# Depuis les sources :
python main.py --debug-all
```

Cette commande démarre un Mage au village, avec les 24 sorts d'origine, les
4 sorts d'exploration ajoutés et les 12 sorts façonnés. Équipements et
consommables du catalogue sont dédoublonnés
par sprite et teinte : les objets qui ont exactement la même apparence partagent
un seul exemplaire. Les règles de mana et de combat restent actives.
Les sauvegardes de test vont dans le sous-dossier `debug-all` du dossier de
données habituel. Chaque lancement de cette commande crée une nouvelle partie ;
pour reprendre la sauvegarde de test dans la même session, revenir au titre puis
choisir Continuer. `--seed 42` peut être ajouté pour fixer la génération.

Choisissez Guerrier ou Mage avant d'arriver au Hameau du Seuil. Le Mage choisit
ensuite un premier sort parmi trois parchemins aléatoires (clic ou touches 1–3).
Chaque tirage de départ favorise très fortement le Commun (poids Rare 3 %,
Épique 0,35 %, aucun Légendaire).
Le Sorcier utilise également trois cartes de parchemins avec leurs effets.
Puis rejoignez
le puits central. Le maître d'armes recycle les objets ; l'enchanteur de la maison
sud-ouest façonne les sorts, renforce l'équipement (+n) et transfère les enchantements.

Le jeu fonctionne sans audio. Les options permettent de régler l'affichage, les
volumes et les animations. Les pixels sont agrandis sans interpolation ; les
marges noires conservent les proportions lors du redimensionnement de la fenêtre.

Les biomes ont maintenant leur ambiance animée : neige dans les galeries gelées
et les cryptes d'ivoire, pluie dans les jardins enfouis, rayons de lumière,
pollen et feuilles au village et dans les jardins d'émeraude. Les torches et la
lave émettent des braises ; l'eau scintille et forme des rides. Les végétaux et
les cristaux bougent légèrement. Les pas soulèvent poussière, neige, herbes,
éclats de glace ou gouttelettes selon le sol. **Options → Ambiance visuelle**
permet de choisir 100 %, 50 % ou 0 % ; **Vitesse animations** règle aussi leur
rythme. Ces effets suivent la carte et le zoom, respectent le brouillard et
ne font avancer aucun tour.
Voir [les ambiances et leur aperçu animé](docs/AMBIANCE.md).

## Contrôles

| Touche | Action |
| --- | --- |
| Flèches, ZQSD ou WASD | Déplacer le personnage sur la grille |
| E | Parler / interagir à proximité / ouvrir un atelier |
| Tab | Ouvrir ou fermer le sac et ses quatre fenêtres internes |
| I | Raccourci facultatif vers l'inventaire |
| J | Journal des quêtes |
| C | Personnage, statistiques et effets |
| G ou M | Grimoire |
| F | Ouvrir / fermer les favoris communs aux sorts et consommables |
| 1 à 0 | Favori attribué, sinon raccourci des dix premiers sorts en exploration |
| 1–4 en combat | Attaquer, spéciale, sorts, objets ; prioritaires sur les favoris, AZERTY et pavé numérique acceptés |
| F1–F4, F6–F10 | Touches supplémentaires attribuables depuis Favoris → Touche |
| Molette, + / − | Zoom fluide entre 8 et 32 pixels par case (16 par défaut) |
| Clic droit maintenu | Déplacer librement la caméra ; marcher reprend le suivi |
| Double-clic dans le sac | Équiper, déséquiper ou utiliser une unité |
| Double-clic dans le stock du marchand | Acheter l'article sélectionné |
| Double-clic dans Vendre / Potions chez le marchand | Vendre un équipement ou une unité de consommable |
| Double-clic dans les favoris | Utiliser une unité ou lancer le sort sélectionné |
| Double-clic gauche sur la carte | Rejoindre une case déjà découverte ; reprise après combat, zoom autorisé pendant le trajet |
| Échap | Retour / menu de pause |
| F5 | Sauvegarder depuis l'exploration |
| F11 | Basculer plein écran / fenêtre |

La marche automatique conserve sa destination pendant le combat et ses menus,
puis recalcule le chemin à la reprise de l'exploration, après victoire ou fuite.
La molette, les touches +/− et les boutons de zoom ne l'interrompent pas.
Une commande manuelle en exploration, une perte de focus, un obstacle bloquant
ou un changement d'étage annule le trajet. Un fondu au noir de 0,75 seconde
à vitesse normale accompagne l'entrée en combat et les changements d'étage,
y compris le retour au village.

Dans les interfaces, utilisez la souris pour sélectionner, **Entrée** pour
valider et **Échap** pour revenir. Les flèches et ZQSD/WASD sont réservées au
déplacement sur la carte. Les quatre fenêtres du sac donnent accès
à l'inventaire, au personnage, au journal et au grimoire, sans mémoriser leurs
raccourcis. Aucune commande textuelle n'est requise.
Une touche d'accès ferme aussi la fenêtre qu'elle ouvre. Les aperçus apparaissent
après une seconde de survol. Un anneau signale les PNJ proches : cliquez pour
cibler, puis appuyez sur **E** pour parler. Marcher contre un PNJ bloque le
déplacement sans ouvrir son dialogue. Les PNJ sont placés dans les salles avec
un passage pour les contourner.
Les actions de combat sont indiquées dans la scène de combat ; une animation ne
déclenche jamais une nouvelle action toute seule.

## Systèmes de jeu

Les règles du jeu terminal servent de référence pour les
rencontres probabilistes, élites, clés et portes, trésors, marchands, casino,
pactes, inventaire, progression et difficulté. Les marchands conservent leur stock
entre les visites et restent accessibles sans limite de visites. Les potions
identiques s'empilent jusqu'à 99 ; les sacs d'objets et de consommables ont un
nombre illimité d'emplacements. Le village offre soins, contrats,
points de retour et ateliers. Le grimoire contient les 24 sorts historiques,
les favoris, les invocations persistantes et leurs recharges.

Le coût du prochain niveau augmente désormais : 60 XP au niveau 1, 76 au
niveau 2, 94 au niveau 3, puis 276 au niveau 10. Les grosses récompenses
conservent leur surplus d'XP. Les objets proposés dans les coffres sautillent
et se balancent comme les portraits des personnages.
Les confirmations de ramassage, de soin, de contrat accepté et de récompense
de quête passent en notifications ; l'avertissement avant rencontre ne demande
plus de clic supplémentaire. Les choix et les résultats de combat restent lisibles.

Les nouveaux étages répartissent 10 à 14 salles de tailles variées sur 72 × 36 cases,
rectangulaires ou à angles arrondis, avec des embranchements et des boucles. Dalles
brisées, gravats, toiles, tonneaux, torches, cristaux et végétation habillent les
salles selon leur biome, avec les tiles du `map_preview` fourni. L'escalier
suivant est tiré au hasard dans une salle, à au moins 24 pas et 16 cases de distance
de l'entrée. Chaque étage garde un thème unique : pierre nue, neige, jardins,
ruines volcaniques, ruines sèches, terre cuite, ivoire ou émeraude. Les trois
dernières ambiances utilisent `variante tileset TOI.png`, décors compris ; elles
apparaissent aux profondeurs 5, 6 et 7 puis dans la rotation de huit biomes.
Un seul panneau fléché est placé juste à côté de l'escalier suivant. Les
décors ressemblant à des panneaux sans direction sont retirés. Les cartes
sauvegardées conservent leur géométrie. Les portes
s'ouvrent sans modifier les murs voisins. Les invocations suivent le héros.

Les nouveaux packs Warrior et Wizard donnent leurs sprites à 52 objets : armes,
bâtons, grimoires, anneaux, amulettes, capuches, gemmes et fioles de mana.
Leurs couleurs natives sont conservées. `--debug-all` contient une unité par
apparence distincte, ainsi que les 41 sorts disponibles. Les variantes sans
objet adapté restent disponibles dans les atlas.

Piles d'or, pièges et sources claires occupent des cases fixes dans les
salles. Marcher sur une pile sautillante la ramasse ; marcher sur une source
rend des PV puis l'épuise. Un piège ne blesse qu'une fois et reste ensuite visible
dans son état épuisé. Les pièges ont 20 % de chances d'être repérables, ou 60 %
sous Clairvoyance ; un piège repéré le reste. Piles et sources sont visibles dès
que leur case est découverte. Ces trois trouvailles ne surviennent plus au hasard
sur une case vide. Les rencontres de combat conservent leur probabilité. Positions,
repérage et épuisement sont sauvegardés, y compris après un retour sur l'étage.

Une source de mana bleue est également placée sur chaque étage, avec le sprite
TOI voisin de la source de vie. Elle restaure 2 mana puis affiche son état vide ;
si le mana est plein, elle reste disponible. Son épuisement est sauvegardé.
Les anciens étages reçoivent une source sans modifier leurs autres événements.

Le choix des sorts en combat affiche une liste illustrée avec leurs coûts,
une jauge de mana et une fiche d'effets chiffrés. Les sorts indisponibles restent
visibles : mana insuffisant, invocation active, recharge ou cible requise.
Un clic sélectionne, puis **Lancer le sort** ou un double-clic lance le sort.
Sélectionner, défiler ou annuler ne consomme ni tour ni mana.
La pagination est commune aux listes de tout le jeu : inventaire, grimoire,
favoris, marchand, recycleur, ateliers, combat, journal, fiches et dialogues.
Un cran de molette change une seule page. Les boutons **Page précédente** et
**Page suivante** suivent la même règle, avec un compteur et des limites.
Dans les fenêtres à deux listes, survolez la liste que vous souhaitez parcourir.
Les doubles événements de compatibilité souris sont ignorés. Les répétitions
de molette dans le même sens à moins de 90 ms sont également filtrées pour éviter
les doubles sauts, même entre deux images. Changer de sens ou utiliser les boutons
reste immédiat ; un défilement continu avance au maximum une page toutes les 90 ms.

Les trois sprites Warrior distinguent petites, moyennes et grosses piles d'or.
Chaque nouvelle salle à clé contient une à trois piles ; leur valeur augmente
avec la profondeur et davantage dans les salles de boss. Les coffres proposent
des équipements de rareté croissante : presque uniquement du commun aux étages
1 à 5, de rares épiques aux étages 6 à 10, puis surtout du rare et un peu d'épique
aux étages 11 à 20. Le légendaire n'apparaît qu'à partir du 11e étage et reste
exceptionnel jusqu'au 20e. Les salles à clé améliorent légèrement les chances.
Chaque coffre de boss garantit au moins deux objets rares ou supérieurs parmi
ses quatre choix, dès le premier étage. Jusqu'à l'étage 5, ce sont au moins
deux rares ; plus bas, les tirages épiques et légendaires sont conservés.
Une seule récompense est récupérable.
Pour le Mage, les quatre choix sont deux équipements non magiques, un équipement
magique et un parchemin. Les deux premiers équipements restent garantis Rare ou
mieux ; l'objet magique et le parchemin suivent la progression de l'étage.
Le renforcement +1 des objets de boss commence à l'étage 21. Les offres d'un autel sont
conservées : annuler le refus ramène aux mêmes choix, sans nouveau tirage.

Deux pièges ordinaires supplémentaires sont prévus par nouvel étage, selon la
place disponible. À partir du troisième étage, une salle très rare peut contenir
un coffre central entouré de pièges de 2 PV. La lave inflige 1 PV par case
parcourue. Les dégâts de piège ou de lave laissent une trace de sang adjacente ;
à 25 % de vie ou moins, une trace apparaît tous les trois déplacements, avec
une courte animation. Ces traces préservent les décors et sont sauvegardées.

Seize nouveaux équipements magiques enrichissent les butins, boutiques et
récompenses : quatre communs, deux rares, cinq épiques et cinq légendaires,
répartis entre six armures, huit accessoires et deux armes. Leurs variantes
utilisent les planches Wizard et les atlas du catalogue. Leurs propriétés innées restent
actives après extraction d'une rune, et peuvent se cumuler avec un enchantement.
Les mentions MAGIQUE et ENCHANTÉ s'affichent ensemble lorsque nécessaire.
Les anciens objets sauvegardés conservent leur fonctionnement d'enchantement.
Le mode `--debug-all` permet d'inspecter immédiatement les seize ajouts.

Vingt armes supplémentaires enrichissent le butin et les
boutiques : haches, dagues, masses, lance, trident, faux, bâtons et sceptres.
L'arme équipée est portée visuellement par le héros uniquement en combat.
Les brassards d'acier sont retirés des nouveaux tirages ; ceux des sauvegardes
deviennent une cotte d'acier en conservant leurs statistiques et améliorations.
Un panneau près de l'escalier du village indique l'entrée du donjon.

Le panneau flottant indique les PV et la réserve de magie : la jauge bleue
représente les emplacements de sorts disponibles pour l'étage.
La réserve se recharge uniquement à la première visite d'un étage inconnu ou
avec une potion. Remonter, retourner au village ou reprendre une sauvegarde
ne rend pas de mana. Les délais des sorts avancent aussi à la découverte d'un
nouvel étage, sans pouvoir être accélérés par des allers-retours.

Translocation téléporte près du prochain escalier descendant, puis se recharge
en un à trois nouveaux étages selon la POUV. Rappel est un sort séparé : son
premier lancer pose une rune animée sur l'étage et les suivants ramènent à cette case. Rune de
vitalité soigne à chaque pas dans sa salle sous un voile vert ; Rune de
puissance augmente la POUV dans sa salle sous un voile bleu. Ces deux runes se
rechargent après deux nouveaux étages. Vision des rois révèle, sur chaque case
déjà découverte qui mène obligatoirement à un combat, le sprite exact du monstre
qui y attend. Obscurité réduit la vision à cinq cases mais ramène les
probabilités de rencontre aléatoire à 35 % de leur valeur ; les cases de
monstre signalées imposent toujours leur combat.

Toucher doré et Prospection partagent une recharge de **3 nouveaux étages**.
Leurs gains de base sont réduits à **9 et 12 or**, avec un bonus de puissance
plafonné à ×2, soit **18 et 24 or maximum**. Les coûts restent de 2 et 3
emplacements. Une potion de mana ne réinitialise pas cette recharge ; le délai
restant est indiqué dans le grimoire et les favoris.

Les sorts façonnés et l'enchantement sont des extensions distinctes. Les fragments
se regroupent par 99 et gardent leurs effets temporaires. Chez l'enchanteur,
choisissez de créer un sort (1 à 3 fragments) ou d'obtenir un bonus permanent
(5 fragments identiques au départ, puis 6, 7, 8… après chaque bonus obtenu,
tous types confondus). Le coût est sauvegardé et les conversions multiples
additionnent chaque palier. Les fragments se revendent 3 or en commun,
6 or en rare et 10 or en épique. Le casino vend ses lots mystères pour
20 or, ou dix tirages indépendants pour 200 or via « 10 tours ».
Pour le Mage, chaque tirage a 3 % de chances de donner un parchemin, appris
directement dans le grimoire ; sa rareté suit les mêmes probabilités que les
équipements du casino. Un parchemin déjà connu restaure une charge dépensée
(également dans les coffres et chez le Sorcier). Les autres gains sont des
équipements. Un achat groupé révèle les dix gains ensemble ; la roue pointe sur le meilleur
lot et les descriptions complètes sont disponibles au survol.
Ces lots sont revendables pour 10 or maximum et ne sont pas recyclables,
afin d'éviter les boucles de profit. Chaque achat fait tourner une roue de bronze
ornée de gemmes et de lumières animées,
qui ralentit jusqu'à la rareté gagnée, puis révèle l'objet. Les probabilités
sont affichées : 9 % de rare et 0,40 % d'épique à l'étage 5,
20 % et 1,50 % à l'étage 10, puis 35 % et 6,70 % à l'étage 20.
Le casino du village suit le plus
haut étage atteint. Le maître d'armes peut recycler les autres
équipements du sac après confirmation. Cochez les objets sur plusieurs pages ou
utilisez « Tout cocher », puis « Recycler ». Les objets portés restent équipés.
Le donjon reste infini : une victoire
termine un combat, sans imposer une fin à la partie.

Chez l'enchanteur, **Renforcer (+n)** présente les objets équipés en cartes, avec
leur image, leurs effets et les valeurs avant/après le +1. Rare : +1 maximum ;
Épique : +2 ; Légendaire : +4, y compris maudit. Le risque de casse dépend du
niveau visé : +1 = 2 %, +2 = 4 %, +3 = 8 %, +4 = 16 %, pour toutes les raretés,
sans multiplicateur de malédiction. Les autres objets maudits gardent leur
exception de limite, avec un risque doublé à chaque niveau et plafonné à 90 %.
Les coûts et la protection par fragment sont conservés. Chaque tentative montre
une montée en puissance à la réussite, une fragmentation à la casse ou un bouclier
si le fragment protège l'objet. « Continuer » attend la fin de l'animation (1,25 s
à vitesse normale) ; la fiche révèle ensuite les nouvelles statistiques.
**Enchanter / désenchanter** permet de cocher plusieurs objets et extrait leurs
bonus magiques dans une rune, puis permet de la poser sur un objet sans
enchantement. La rune est consommée à la pose et peut être extraite à nouveau.
L'objet source conserve ses statistiques de base, son +n et ses malédictions.
La fiche Équipement affiche les bonus apportés par l'objet porté. En combat,
les consommables montrent leur icône et leur effet. Un clic sélectionne l'objet ;
le bouton **Utiliser** ou un double-clic consomme une seule unité. Annuler ne
consomme rien. Une invocation ne peut
plus être renvoyée pendant le combat. Chez le marchand, les services affichent
la clé et le parchemin avec l'effet du sort proposé.

Le HUD affiche uniquement les **effets temporaires** : potions (tours), fragments
(combats), sorts d'exploration (étages), Vision des rois / Obscurité (étage courant)
et runes tant que le héros reste dans leur salle. Sur la carte, des icônes seules
s'alignent en haut à droite sur deux rangées maximum ; en combat, un petit bandeau
garde les actions accessibles. Aucun encadré, titre, nom ou compteur permanent.
Les sorts utilisent les parchemins natifs par rareté, les fragments leurs gemmes
Warrior, et les potions/runes des fioles, sigils et amulettes de Xevin Wizard.
Un survol de 250 ms révèle le nom, l'effet et sa durée complète. Les mêmes assets
illustrent l'onglet Effets actifs, qui conserve ses textes détaillés.
Les bonus permanents, équipements,
invocations persistantes et recharges ne figurent pas dans ce HUD. Les effets
expirés disparaissent automatiquement ; consulter les effets ne les consomme pas.

La fiche **Personnage** (C) est organisée en cinq onglets : vue d'ensemble avec
portrait, jauges PV/mana, XP, quatre statistiques et équipement ; effets actifs
avec leurs durées ; autels ; magie et recharges ; permanents avec leur source.
Les listes utilisent la molette et les boutons de pagination communs. Survolez
une statistique, un objet ou une ligne pour ses détails, sans perdre la séparation
entre effets temporaires et permanents.
Les icônes de la fiche sont choisies selon l'effet, pas seulement sa source :
boucliers pour la défense/les épines, bottes pour l'esquive, fioles pour le mana,
bâtons et grimoires pour la magie, anneaux pour la précision/vol de vie, gemmes
pour les fragments et pièces pour la fortune. TOI, Items, Warrior et Xevin Wizard
sont réutilisés sans recoloration ; les invocations montrent leur créature et
leurs recharges le parchemin du sort. Les autels reconnaissent l'effet de leurs
anciens textes, sans réécrire l'historique ni modifier les sauvegardes.
Les objets enchantés portent un cadre bleu animé dans les listes et les fiches,
ainsi que dans les coffres et les résultats du casino. Quinze variantes de runes
peuvent enrichir les nouveaux butins, dont vision, furie, fortune et durée des
fragments. La chance d'ajouter une rune est de 14 % / 44 % / 69 % / 99 %
pour Commun / Rare / Épique / Légendaire. Le vol de vie a un poids de tirage
quatre fois plus faible, aussi bien pour la rune Vampire que pour les objets
qui le possèdent d'origine. Les objets déjà enchantés gardent leurs bonus. Le mode `--debug-all`
fournit aussi les quinze runes pour les essayer chez l'enchanteur.
Les runes sont sauvegardées avec le joueur. Chaque sort lancé affiche son nom
et un effet visuel, y compris les soins, invocations et sorts d'exploration.
Les effets d'exploration et les variations de PV suivent le centre du personnage,
y compris pendant le déplacement de la caméra ou le zoom. Le gain de niveau
déclenche une onde dorée et un grand texte pendant deux secondes. Le fond du
panneau PV/mana est translucide pour laisser voir les éléments de la carte.
Les flèches ne déplacent plus la sélection dans les interfaces. Tab permet de
parcourir les boutons des menus simples ; dans le sac et les favoris, il ferme
la fenêtre comme auparavant.

## Première aventure : La Cloche du Seuil

Au hameau, demandez son contrat à **Borin**. Le **Gardien de la Cloche**
attend à l’étage 5. Quand sa visière s’illumine et que l’onde est annoncée,
**Garde [5]** consomme le tour et réduit l’impact. Après la victoire,
revenez parler à Borin pour terminer le chapitre. Les profondeurs restent
accessibles et les contrats suivants utilisent leur fonctionnement habituel.

Le titre et le village partagent une musique ; le donjon et les boss ont
leur propre boucle. Les volumes restent réglables séparément.

## Sauvegarde et options

Si une partie existe, **Nouvelle partie** demande confirmation. Au premier
enregistrement de la nouvelle partie, l’ancienne est copiée dans
`save.previous.json`. Pour la restaurer manuellement, fermer le jeu,
mettre `save.json` de côté, puis copier `save.previous.json` sous le nom
`save.json`.

La sauvegarde `save.json` et les options `settings.json` sont placées dans
`user_data/` pour un lancement depuis les sources, et dans
`%LOCALAPPDATA%\ROGMINAL\` pour l'exécutable Windows.
**Continuer** reprend la sauvegarde depuis le titre. Sauvegardez pendant
l'exploration ; les décisions en cours d'un combat ou d'un dialogue ne sont pas
des points de sauvegarde. La sauvegarde automatique utilise les derniers points
sûrs d'exploration, notamment au retour des menus et aux changements d'étage.
En combat, la dernière sauvegarde d'exploration est conservée.

La variable d'environnement `ROGMINAL_DATA_DIR` permet de choisir un autre dossier,
notamment pour les tests. Les lancements limités par `--frames` n'enregistrent pas
automatiquement une partie.

Le format inclut le joueur, les équipements, les sacs, les sorts, les fragments,
les quêtes, les étages visités, la découverte de la carte et l'état du hasard.
Voir [PERSISTENCE.md](PERSISTENCE.md) pour les détails du format.

## Vérifications

```powershell
python -m unittest discover -s tests -v
python main.py --headless --frames 5
python main.py --headless --play --seed 42 --frames 5 --screenshot artifacts/village.png
```

`--headless` utilise les pilotes SDL de test et `--frames` ferme automatiquement
le programme après le nombre d'images demandé. Ces parcours automatisés ne
remplacent pas un essai humain de tous les écrans.

Le banc de mesure `python tools/benchmark_performance.py --output artifacts/performance.json`
compare le village, le donjon, trois niveaux de zoom, un sac de 1 800 objets et
les sauvegardes de plusieurs tailles. Il utilise uniquement des données
temporaires. Voir [l'optimisation du 30 septembre](docs/PERFORMANCE.md) pour les
mesures avant/après, les corrections et les limites du test.

Le fichier `rpg_roguelike_terminal.py` conserve la référence historique. L'outil
`python tools/extract_core.py` régénère les règles sans dépendance graphique à
partir de cette référence et applique les adaptations documentées. Il ne doit pas
être utilisé pour écraser des modifications manuelles non reportées dans l'outil.

## Créer ROGMINAL.exe

Depuis Windows, dans le dossier du projet :

```powershell
python -m pip install -r requirements-build.txt
powershell -NoProfile -ExecutionPolicy Bypass -File tools/build_windows.ps1
```

Le résultat est **`dist/ROGMINAL.exe`**, un exécutable autonome sans fenêtre console.
Il embarque Python, pygame-ce et les assets déclarés dans `ROGMINAL.spec`.
Le dossier `build/` contient les fichiers intermédiaires. Les sauvegardes restent
en dehors de l'exécutable et de son dossier temporaire d'extraction.

Le script compile dans un dossier intermédiaire, conserve l'ancien exécutable
dans `build/executable-backups/`, puis installe le nouveau seulement si le jeu
est fermé. Les modules Python sont extraits au démarrage dans le dossier privé
de la session : les imports tardifs, notamment la navigation au clic, ne relisent
plus l'archive d'un exécutable remplacé pendant la partie.

Vérification limitée à cinq images, sans ouvrir une session de jeu permanente :

```powershell
$testProcess = Start-Process -FilePath '.\dist\ROGMINAL.exe' -ArgumentList '--headless', '--frames', '5' -WindowStyle Hidden -Wait -PassThru
$testProcess.ExitCode
```

La configuration suit les mécanismes officiels de [fichiers spec PyInstaller](https://pyinstaller.org/en/stable/spec-files.html)
et de [chemins de ressources embarquées](https://pyinstaller.org/en/stable/runtime-information.html).

## Graphismes et crédits

Les sources, auteurs, licences et adaptations des illustrations figurent dans [les crédits](CREDITS.md). Les planches de cette édition se trouvent dans `assets/atlases/`. Plusieurs armes et pièces d’équipement partagent une silhouette, avec des teintes distinctes.

## Organisation

| Dossier / document | Rôle |
| --- | --- |
| `rogminal/core/` | Règles, décisions, magie et sauvegarde, sans pygame |
| `rogminal/graphics/` | Assets, carte, caméra, effets et audio facultatif |
| `rogminal/ui/` | Inventaire, marchand, grimoire, combat et dialogues |
| `tests/` | Non-régression des règles et parcours graphiques automatisés |
| `GRAPHICAL_MIGRATION_PLAN.md` | Audit initial, architecture et jalons |
| `docs/REGRESSION_FIXES.md` | Corrections isolées des anomalies historiques |
| `todo.txt` | Demandes en cours et état de leur réalisation |
