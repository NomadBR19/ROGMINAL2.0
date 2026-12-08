# Ajustements demandés pour la version graphique

Le profil `player.streamlined = True` est activé par `Engine.start()` dans les
nouvelles parties et les parties reprises. Ces changements répondent à la
demande de réduire les limites de boutiques, de piles et les sous-menus.
Un `Player` créé directement avec les règles conserve le comportement de
référence, utilisé par les tests de parité avec le monolithe intact.

## Progression et confirmations

La marche automatique garde sa destination pendant les combats, leurs menus
de sorts/objets et les récompenses qui suivent. Au retour à l'exploration,
le chemin est recalculé depuis la position réelle sur les cases découvertes.
La molette, les touches +/− et les boutons du HUD peuvent zoomer sans annuler
le trajet. Une arrivée sur la dernière case ne produit aucun déplacement
supplémentaire. Mort, perte de focus, changement d'étage, destination devenue
inaccessible ou nouvelle commande manuelle en exploration annulent le trajet.
Les blessures de terrain continuent d'arrêter la marche.

Un fondu passant par le noir accompagne l'entrée en combat et les changements
d'étage, village compris : 0,75 seconde à vitesse d'animation normale,
avec 30 % pour assombrir l'image précédente et 70 % pour révéler la nouvelle.
Il ne consomme aucun tour ni hasard de jeu et ne se répète pas à chaque action
de combat. Aperçu du fondu et du nouveau mage (`artifacts/combat-entry.gif`).

Les autels conservent leurs deux offres par étage dans `player.altar_offers`.
Annuler la confirmation de refus ou saisir un choix invalide ramène aux mêmes
offres. Accepter une offre ou confirmer le refus consomme toujours l'autel.

Les coffres graphiques utilisent `core/treasures.py` : trois choix pour un coffre
ordinaire ou une salle à clé simple, quatre pour un boss. Rééquilibrage du
1er octobre 2026 : les coffres ordinaires et à clé simple n'ont pas de rareté
garantie ; les boss garantissent au moins deux choix rares ou supérieurs.
Les probabilités de base ci-dessous sont celles de chaque objet
proposé dans un coffre ordinaire, et non celles du meilleur choix du coffre :

| Étage | Commun | Rare | Épique | Légendaire |
| --- | --- | --- | --- | --- |
| 0–1 | 99 % | 1 % | 0 % | 0 % |
| 5 | 97 % | 3 % | 0 % | 0 % |
| 6 | 95 % | 4,8 % | 0,2 % | 0 % |
| 10 | 70 % | 29 % | 1 % | 0 % |
| 11 | 40 % | 57 % | 2,95 % | 0,05 % |
| 20 | 15 % | 75 % | 9,8 % | 0,2 % |
| 30 | 5 % | 64 % | 30 % | 1 % |
| 50 | 0 % | 40 % | 55 % | 5 % |
| 100 et plus | 0 % | 15 % | 65 % | 20 % |

Les poids évoluent linéairement entre ces jalons. La première carte du donjon,
numérotée 0, utilise les probabilités de l'étage 1. Les salles à clé multiplient
les poids non communs par 1,25. Les boss les multiplient par 1,5,
puis le tirage normalise ces poids.

**Chaque coffre de boss garantit au moins deux objets rares ou supérieurs**,
à tous les étages. Les quatre raretés sont d'abord tirées selon la profondeur.
Si moins de deux choix atteignent le rare, des choix communs pris au hasard
deviennent rares jusqu'à atteindre ce minimum. Les objets déjà rares, épiques
ou légendaires ne sont jamais diminués. Les deux autres choix peuvent donc
eux aussi être rares ou meilleurs, selon le tirage naturel.

Aux étages 0 à 5, il y a toujours au moins deux rares. Aucun épique avant
l'étage 6, aucun légendaire avant l'étage 11. La garantie ajoute uniquement
des rares et n'augmente pas les probabilités d'épique ou de légendaire.
Le joueur ne récupère toujours qu'un seul objet parmi les quatre propositions.
Les coffres ordinaires et à clé simple conservent leurs probabilités précédentes.

Le renforcement +1 des objets de boss commence désormais à la profondeur 21,
dans la limite de leur rareté (donc pas sur les communs). Les enchantements
suivent toujours les chances habituelles de la rareté obtenue. Les modèles
partagés et les objets déjà possédés restent inchangés. Les coffres des
salles à clé simple portent désormais le type `locked` ; leurs portes gardent
le type `normal` et consomment la même clé qu'avant.

Les piles d'or ont trois tailles. Leur base vaut respectivement `4+d`, `9+2d`
et `18+3d`, avec une variation de ±15 %. Chaque salle à clé contient une à trois
piles supplémentaires : valeurs ×1,5 en salle simple, ×2,5 en salle de boss,
où les grosses piles sont aussi plus fréquentes. Placement, montant et état
ramassé sont persistants. Les anciennes salles encore fermées sont reconnues
lorsque leur géométrie correspond ; l'or déjà enregistré reste inchangé.

Une case adjacente à la descente est réservée au panneau dès la génération,
avant les rencontres, objets et dangers. Le panneau pointe vers l'escalier,
y compris verticalement, en conservant son poteau droit.

Toucher doré et Prospection partagent une recharge de trois nouveaux étages.
Lancer l'un bloque les deux jusqu'à la découverte de trois étages supplémentaires.
Les revisites, le village, les potions et les sauvegardes ne réduisent pas cette
recharge. Les coûts restent de 2 et 3 emplacements, mais les gains de base sont
réduits à 9 et 12 or, avec un multiplicateur de puissance plafonné à ×2 :
maximum 18 et 24 or par lancement. Grimoire et favoris affichent la recharge
commune ; un essai bloqué ne consomme ni magie ni tour. Ces règles s'appliquent
au profil graphique, via `core/gold_magic.py` et l'extracteur reproductible.

Le double-clic sur une case déjà découverte prépare un chemin cardinal limité
aux cases explorées, même hors du champ de vision actuel, sans PNJ bloquant.
Les cases jamais explorées sont exclues du trajet. Chaque pas passe par le moteur
habituel, à intervalles de 0,13 seconde. Nouvelle commande, perte de focus,
obstacle, rencontre, interface ou perte de PV interrompent le trajet.
Les favoris répondent au double-clic par la même action validée que leur bouton
Utiliser : une unité ou un sort, et un seul tour en combat. Les flèches ne
modifient plus la sélection dans les interfaces.

Les nouveaux étages prévoient deux pièges ordinaires supplémentaires. À partir
de l'étage d'indice 2, un tirage de 2 % peut transformer une salle suffisamment
grande et libre en salle piégée avec coffre central ; sans salle compatible,
l'étage reste ordinaire. Les pièges de cette salle infligent chacun 2 PV et sont
à usage unique. La lave inflige 1 PV par case parcourue, jamais selon le temps.
Les pièges et la lave produisent une trace adjacente. À 25 % de vie ou moins,
une trace apparaît tous les trois pas ; le compteur se réinitialise au premier
pas effectué au-dessus du seuil. Les traces restent limitées à 64 par étage,
ne remplacent aucun décor et apparaissent en 0,35 seconde.

`visited_magic_floors` mémorise les étages effectivement visités. La recharge
et le décompte des délais de sorts n'arrivent qu'à la première entrée ; le
village ne recharge pas. Une potion continue à restaurer des emplacements.
Les anciennes sauvegardes reprennent leurs étages découverts comme visités,
sans épuiser ni remplir la réserve en cours. Les étages générés mais jamais
visités restent éligibles à leur première recharge.

Les nouveaux équipements sans bonus peuvent recevoir une des quinze runes
de `core/enchantments.py` : chance de 14 % en commun, 44 % en rare, 69 % en
épique et 99 % en légendaire, soit une baisse d'un point à chaque rareté.
La rune Vampire reçoit un poids de 0,25 contre 1 pour chaque autre rune :
environ 1,75 % des runes ajoutées lorsque les quinze effets sont disponibles.
Les objets avec vol de vie intrinsèque reçoivent aussi un poids de 0,25 au sein
de leur rareté dans les butins, boutiques, coffres et casino. Les chances de
rareté restent inchangées. Les bonus existants et les malédictions sont
conservés. Vision, furie, fortune et durée des fragments rejoignent les effets
extractibles ; leurs mécaniques sont celles du moteur. Le cadre bleu animé
signale un bonus extractible, indépendamment de la rareté et du renforcement.

Dans la campagne graphique, le coût du prochain niveau vaut
`60 + 15 × (niveau − 1) + (niveau − 1)²`, contre un coût constant de 40 XP
auparavant. Chaque niveau gagné dans une même récompense utilise son propre
coût, et le surplus est conservé. HUD, fiche et résumé du personnage partagent
le même calcul. Les niveaux, statistiques et XP des sauvegardes existantes ne
sont pas réinitialisés. Le changement est reproductible via
`ProgressiveExperience` dans `tools/extract_core.py`.

Le client transforme les accusés de réception de ramassage, soins réussis,
contrat accepté et quête récompensée en notifications. Le message avant une
rencontre est également non bloquant. Les messages sont conservés dans
l'historique de présentation, et les effets de gains sont calculés après toute
la chaîne. Les décisions, erreurs, tutoriels, récits et résultats de combat
restent interactifs. La liste explicite figure dans `ui/notifications.py`.

`--debug-all` donne 36 sorts et un exemplaire par apparence du catalogue
(103 actuellement, dont 90 équipements et 13 consommables). Ce mode démarre
une partie de Mage avec ses propres fichiers dans `debug-all`. Il ne modifie
ni les modèles d'objets partagés ni les tirages aléatoires du moteur.

## Boutiques

Les tirages de butin, coffres et boutiques du profil graphique utilisent aussi
les vingt armes de `core/equipment.py`, associées directement à `Items.png`.
Les brassards d'acier ne sont plus tirés. La migration les remplace par une
cotte d'acier dans le sac, l'équipement et les stocks sauvegardés, sans toucher
aux statistiques, runes ou renforcements.

Les boutiques peuvent être consultées sans limite et sans paiement d'accès.
Leur stock reste fini : chaque article, clé et parchemin acheté disparaît
durablement de ce comptoir. Fermer puis rouvrir ne renouvelle pas les offres et
ne consomme aucun nouveau tirage aléatoire.

Le joueur conserve `shop_stocks`, indexé par le comptoir, l'étage effectif et,
pour le marchand du village, le plus haut palier atteint. Chaque palier du
village dispose donc de sa sélection ; un retour au même palier retrouve le
stock restant. Ces stocks sont sauvegardés en JSON avec la partie. Les prix,
tables de loot et quantités initiales restent ceux des règles natives.

Le marchand du village ouvre directement la boutique. L'installation du casino
reste disponible depuis un bouton du marchand (commande interne `b`) et coûte
toujours 500 or. Le casino vend uniquement un équipement aléatoire garanti,
pour 20 or. Les nouveaux lots portent un marqueur persistant : leur revente
est plafonnée à 10 or et leur recyclage est refusé, y compris via « Tout recycler ».
Extraction, transfert et renforcement conservent cette provenance. Leur description
indique ces conditions avant revente. Les anciens objets ne sont pas requalifiés.

La roue du casino tourne pendant 2,9 secondes à vitesse d'animation normale,
avec une accélération douce puis un ralentissement progressif, et révèle le lot.
Sa couronne de bronze porte des lumières animées ; les secteurs gravés, les gemmes
et le moyeu facetté reprennent les couleurs des raretés. La rotation reprend
l'orientation affichée sans saut. Les secteurs ont une surface
proportionnelle aux probabilités affichées. Le lot est tiré une seule fois au
paiement ; l'animation ne consomme pas de hasard de jeu. Les clics répétés,
Entrée et Échap ne déclenchent pas un deuxième achat pendant la rotation.

Le bouton « 10 tours · 200 or » réalise dix tirages indépendants en une fois,
avec les mêmes probabilités que dix achats unitaires. Le paiement et l'ajout
des dix objets sont faits ensemble, après vérification de l'or et de la place
disponibles. Une seule animation met en avant le meilleur lot, puis une grille
affiche les dix gains et leurs descriptions au survol. Aucune rareté n'est
garantie par l'achat groupé. Les restrictions de revente et de recyclage
s'appliquent à chacun des dix objets.

Les probabilités propres au casino (`core/casino.py`) suivent ces jalons,
avec interpolation linéaire entre les étages :

| Étage | Commun | Rare | Épique | Légendaire |
| --- | --- | --- | --- | --- |
| 0 | 93,80 % | 6 % | 0,20 % | 0 % |
| 5 | 90,60 % | 9 % | 0,40 % | 0 % |
| 10 | 78,50 % | 20 % | 1,50 % | 0 % |
| 20 | 58 % | 35 % | 6,70 % | 0,30 % |
| 30 | 40 % | 45 % | 13,50 % | 1,50 % |
| 50 | 15 % | 55 % | 26 % | 4 % |
| 100 et plus | 2 % | 43 % | 43 % | 12 % |

Le casino du village utilise le plus haut étage atteint. Les lots n'ont pas de
renforcement +n offert. Les probabilités des coffres, leurs garanties de boss
et les règles de revente/recyclage restent celles de leurs systèmes respectifs.
Aperçu animé de la roue (`artifacts/casino-wheel.gif`).

Les cartes de dialogue et notifications ont désormais un fond sombre à 220/255
d'opacité, avec un cadre plus visible. Le panneau compact PV/mana conserve son
opacité légère à 65/255 pour laisser voir la carte.
Le renforcement reste chez l'enchanteur. Un solde insuffisant empêche l'achat
sans débit ni tirage aléatoire.

## Consommables

Les sacs d'équipements et de consommables n'ont plus de limite d'emplacements
dans la campagne graphique, y compris après reprise d'une ancienne sauvegarde.
Les consommables se regroupent par 99 exemplaires ; une pile supplémentaire est
créée au besoin. La vente, l'utilisation et le jet fonctionnent par unité ou pile.

Les éclats sont désormais nommés fragments, y compris ceux des anciens sacs,
sans perte de quantité ni de favoris. Les piles montent à 99 et ne se convertissent
plus automatiquement. L'enchanteur échange 5, puis 6, 7, 8… fragments identiques
contre chaque bonus permanent natif. Le compteur est commun à tous les types
et raretés de fragments. Les conversions multiples additionnent les coûts
successifs : 11 fragments pour les deux premiers bonus, 18 pour les trois
premiers. Les reliquats restent dans le sac. Le coût suivant et le coût total
sont affichés avant l'achat. Les fragments se revendent 3 / 6 / 10 or en
Commun / Rare / Épique, au lieu de 70 à 85 or. Leur prix d'achat est conservé.
Les recettes
de sorts consomment 1, 2 ou 3 fragments du même stock. Les contrôles préalables de
recyclage et de façonnage utilisent la même taille de pile que le joueur.
Le recyclage permet de cocher des objets sur plusieurs pages. « Tout cocher »
sélectionne tous les équipements éligibles ; « Recycler » présente ensuite la
confirmation. Les objets portés restent équipés et les lots du casino sont exclus.

Les transformations reproductibles sont isolées dans `StreamlinedGameplay`
dans `tools/extract_core.py`. `tests/test_streamlined.py` vérifie les accès
répétés, les stocks épuisables et sauvegardés, la séparation entre comptoirs et
paliers, l'achat du casino, les piles, les fragments et les contrôles de
recyclage/façonnage. Les suites de référence continuent à tester un joueur sans
ce profil.

## Interactions avec les personnages

Parler ou consulter un service est possible depuis la case actuelle ou une
case voisine dans les quatre directions. Une cible cliquée valide est
prioritaire, puis le personnage devant le joueur, puis les autres voisins.
Une cible diagonale ou distante n'étend jamais la portée. Les personnages et
comptoirs bloquent le déplacement : tenter d'avancer sur eux laisse le joueur
devant eux, sans dialogue ni rencontre. Il faut appuyer sur E pour ouvrir leur
service. Même un déplacement de plusieurs cases s'arrête devant le personnage
rencontré.

Les escaliers exigent toujours de se tenir dessus. Les portes conservent
l'ouverture par déplacement et la consommation de clé ; les trésors restent
ramassés en marchant. Les autels sont accessibles de près sans bloquer le sol.
Les coordonnées de quête utilisent la position du PNJ sélectionné et les
transitions d'étage conservent leurs positions d'arrivée.

Les acteurs sont installés à l'intérieur d'espaces de salle de 3×3 cases libres,
avec un chemin pour les contourner. Ceux générés dans un couloir sont déplacés
vers un intérieur accessible, sans modifier le terrain ni le hasard. Les
villageois qui se promènent restent dans de tels espaces sûrs. Sur une carte
personnalisée dégénérée sans salle, un acteur impossible à replacer devient
traversable pour éviter de bloquer la progression.

Les points d'interaction (PNJ, boutiques, autels, casinos, coffres, objets à
ramasser, élites, portes et escaliers) gardent au moins une case d'écart, y
compris en diagonale. La génération et la reprise des cartes appliquent le même
placement déterministe ; les PNJ mobiles respectent aussi cet espacement.
Les décors et événements de passage (or, sources, pièges) gardent leurs règles
de placement propres. Les escaliers et trésors des salles à clé restent en place.
Une ancienne porte trop proche d'une autre peut changer de case sur le même mur
de sa salle, sans ouvrir le passage ni changer le type de clé. Les PNJ déplacés
conservent leurs quêtes, les coordonnées du donneur et leur état de découverte.

## Rôles du village et équipement

Le maître d'armes se consacre au recyclage. Un enchanteur distinct, installé
dans la maison sud-ouest du village, propose les sorts façonnés et le
renforcement d'équipement. Le renforcement +n réemploie la transaction du
casino, avec ses coûts, limites, risques de casse et protection par fragment
pour les objets maudits. Le casino conserve aussi ses propres services.

L'enchantement est désormais un service distinct : les bonus spéciaux positifs
(régénération, épines, vol de vie, esquive, poison et magie) s'extraient gratuitement
en une rune transférable. L'objet est conservé avec ses stats, son +n et ses traits
négatifs ; l'application consomme une rune et exige un objet sans enchantement.
Le +n n'amplifie plus les bonus spéciaux, pour éviter de multiplier leur puissance
par des extractions répétées. Les bonus des objets déjà sauvegardés sont conservés.

Les objets équipés peuvent être déséquipés sans limite de place dans le sac.
Les bonus sont retirés une fois et les PV restent bornés.

## Classe, nouvelles cartes et favoris

Le client propose Guerrier ou Mage avant le premier affichage du village.
Une sauvegarde ancienne sans classe repasse par ce choix, en conservant son
contenu. L'enchanteur est ajouté aux anciens villages lors de leur reprise.

`Floor(depth, graphical=True)` utilise `core/layout.py` : 10 à 14 salles réparties
par subdivisions aléatoires sur 72 × 36 cases. Tailles, positions, embranchements
et boucles varient à chaque génération. Les couloirs rejoignent
les faces des salles sans traverser une troisième pièce. Les portes, chambres
verrouillées et récompenses conservent leurs règles. Seuls les nouveaux étages
emploient ce plan ; une grille déjà sauvegardée n'est pas régénérée.

L'arrivée peut se trouver dans n'importe quelle salle. L'escalier descendant est
choisi aléatoirement parmi les intérieurs à au moins 24 pas de marche et 16 cases
de distance de Manhattan ; le choix n'est plus systématiquement le point le plus
éloigné. Les étages conservent un biome unique, y compris sur les cartes chargées :
pierre nue, neige, pierre végétalisée, ruines volcaniques, ruines sèches.
Eau et glace sont passables ; la lave inflige désormais 1 PV par pas.

Les touches 1–4 en combat ont priorité sur les favoris. Les autres touches
attribuées restent utilisables ; le panneau F permet toujours de lancer un favori.
Les effets d'exploration sont attachés au centre visuel du héros et suivent le
zoom et la caméra. La montée de niveau dure deux secondes, sans bloquer les tours.

Le menu F réunit les sorts marqués FAV et les consommables favoris. Chaque entrée
peut recevoir une touche numérique ou F1–F4/F6–F10 ; F5 et F11 restent réservés.
Les identités stables permettent de conserver un raccourci après déplacement
d'une pile, épuisement et réapprovisionnement. Les actions passent par les
services natifs et conservent leurs coûts et leur consommation de tour.

Les invocations sont représentées derrière le joueur sans collision ajoutée.
Les squelettes de la horde se suivent en file sur les cases parcourues par le
joueur, en respectant les virages. Ils s'alignent aussi derrière lui en combat.
Aucun compteur d'effectif n'est affiché et chaque membre possède son sprite.
La jauge « Mana » représente les emplacements existants ; aucune seconde monnaie
magique n'est introduite.

Le bandeau supérieur conserve niveau, expérience, or et clés ; les PV et le mana
restent dans le panneau flottant. Les cartes d'événement et notifications utilisent
le même fond translucide que ce panneau. Les acquisitions affichent leur rareté
en couleur. Les gains d'or suivent le centre du héros, la caméra et le zoom.
L'image rémanente reprend la silhouette de sa classe en bleu translucide, en
exploration comme en combat, sans modifier le sprite du personnage.

Le boss conserve son repère rouge sur la carte mais utilise le sprite de son
monstre en combat, y compris dans les sous-menus. Les cartes de trésor affichent
les enchantements avant le choix. La fiche d'un objet magique porte la mention
« RARETÉ MAGIQUE ». I ferme aussi les messages intermédiaires de l'inventaire.
Les touches de fenêtres et Échap doivent être relâchées avant une nouvelle action,
pour éviter de rouvrir un menu ou de passer en pause par répétition de touche.

## Ateliers, équipement et combat

Le renforcement présente les objets équipés en cartes illustrées, avec les cinq
statistiques actuelles et leur valeur après +1, les effets et le risque de casse.
L'aperçu utilise la formule de la transaction. Une casse anime le sprite en
fragments sans consommer de hasard de gameplay ; protection, coût et caps sont
conservés. La fiche d'un objet porté montre ses bonus, sans simuler son retrait.

Le désenchantement accepte plusieurs objets équipés ou dans le sac, sur plusieurs
pages. La sélection est entièrement validée avant extraction : une rune par
objet, statistiques de base, +n, malédictions et provenance casino conservés.

Le double-clic vend une seule unité dans les onglets Vendre et Potions du marchand.
Les services montrent une clé TOI et un parchemin Wizard, avec l'effet du sort.
Le sélecteur de consommables en combat affiche cinq lignes par page avec icônes,
quantités et effets chiffrés. Un clic sélectionne sans consommer ; le bouton
« Utiliser » ou un double-clic sur la même ligne utilise une unité et un tour.
Changer de page ou rouvrir la fenêtre efface la sélection. Le bouton et la commande de renvoi d'invocation en
combat sont supprimés ; le renvoi reste disponible en exploration.
