# Assets de ROGMINAL graphique

## Inventaire complet et provenance

Les attributions et les licences de l’édition publique figurent dans [CREDITS.md](CREDITS.md). Le tableau et les descriptions ci-dessous documentent les ressources de développement et les coordonnées historiques du moteur. Dans cette édition, `assets/atlases/equipment.png` est le PNG original de Newc42. La planche DantePixels reste un fichier installé localement (voir [CREDITS.md](CREDITS.md)) et `weapons.png` reste la planche de secours quand elle n’est pas installée. `terrain.png` occupe l’emplacement de la variante TOI. Les références annotées du développement sont archivées séparément.

| Fichier fourni | Dimensions / structure | Utilisation |
| --- | --- | --- |
| `toi/tileset.png` | 192 × 176 px ; grille de 24 × 22 cellules de 8 × 8 | Atlas principal du donjon, décors, potions, armes, objets |
| `toi/tileset.tsx` | Tiled 1.4.1, 24 colonnes, cellules 8 × 8 | Métadonnées inspectées ; pas chargé pendant le rendu |
| `toi/map.tmx` | Exemple orthogonal 100 × 100, 10 000 GID, 147 valeurs différentes, GID maximal 482 | Référence visuelle, ne remplace pas la génération procédurale de ROGMINAL |
| `toi/tileset_preview.png` | 1564 × 880 px | Aperçu d'audit uniquement |
| `toi/map_preview.png` | 1591 × 895 px | Aperçu d'audit uniquement |
| `chare_static/chars.png` | 120 × 84 px ; 54 personnages statiques | Personnages, PNJ, monstres |
| `chare_static/chars_preview.png` | 960 × 672 px | Aperçu d'audit uniquement |
| `asset to mob.png` | Planche annotée fournie par l'utilisateur | Référence des associations de personnages, PNJ et monstres |
| `asset to mob 2.png` | Deux portraits annotés fournis par l'utilisateur | Casino doré et recycleur vert au bandeau rouge |
| `Weapons Asset 16x16/Full Sheet.png` | 80 × 384 px ; 5 × 24 cellules de 16 px | 100 cellules utilisées : 34 objets existants et 66 nouveaux |
| `Items.png` | 176 × 112 px ; grille de 11 × 7 cellules de 16 × 16 | Équipements et fioles complémentaires, couleurs natives |
| `variante tileset TOI.png` | 192 × 176 px ; même grille TOI de 8 px, alpha natif | Terre cuite, ivoire et émeraude : murs, sols et décors assortis |
| `warrior-items__asset.png` | 64 × 53 px ; quatre colonnes de 16 px, rangées irrégulières | Couteaux, épées, hache, marteau et gemmes |
| `xevin-wizard-items__asset.png` | 64 × 128 px ; grille de 4 × 8 cellules de 16 px | Bâtons, livres, anneaux, amulettes, capuches, sigils et fioles de mana |
| `dungeonui.v1.png` | 506 × 396 px | Cadres des panneaux, fenêtres, boutons et bandeaux |
| `DungeonFont.ttf` | TrueType, famille DungeonFont, version 1.1 | Logo de l'écran titre uniquement |

Les PNG ont été inspectés, ainsi que les tables `name` et `cmap` de la police. Aucun son, musique ou cycle d'animation n'a été fourni. TOI et Chare emploient le fond opaque RGB **(14, 7, 27)**, rendu transparent pour les sprites et décors superposés ; le terrain reste opaque. Le fond noir RGB **(0, 0, 0)** du PNG d'interface devient transparent lors de son chargement. `Items.png` dispose d'un canal alpha natif ; il est fourni sans métadonnée de provenance ou de licence.

**Incohérence TSX :** `tilecount="768"`, mais le PNG ne contient que 528 cellules. Le chargeur utilise les dimensions réelles du PNG et vérifie chaque rectangle. Aucun accès aux 240 cellules inexistantes.

## Convention et implémentation

Le mapping central est `rogminal/graphics/assets.py`. Les coordonnées des tables de cellules sont **(colonne, ligne), base zéro** ; les rectangles marqués « pixels » sont **(x, y, largeur, hauteur)**. Les surfaces retournées sont partagées et doivent être considérées comme immuables. Aucun filtrage bilinéaire : les mises à l'échelle utilisent `pygame.transform.scale`, au plus proche voisin. Les fichiers source restent inchangés. La carte utilise **16 px par case par défaut** ; la molette, `+` et `-` ajustent progressivement le zoom entre **8 et 32 px**. Une carte plus petite que la vue est centrée. Le clic droit maintenu libère la caméra ; marcher reprend le suivi.

`AssetManager(root=None)` fournit `sprite(name, scale=1)`, `tile(kind, variant=0, scale=1)`, `item(item, scale=1)`, `decoration(name, scale=1)`, `font(size)` et `display_font(size)`. Atlases, découpes, tailles et polices sont mis en cache. Un atlas ou une découpe manquants emploient le losange de secours centralisé. Une décoration de nom inconnu utilise l'herbe disponible. Les cadres UI ont leur propre cache de dimensions dans `UI.frame`.

## Personnages Chare

Rectangle source : **(8 + 12 × colonne, 8 + 12 × ligne, 8, 8)**. Les espaces de 4 px et le cadre décoratif ne sont pas intégrés aux sprites.

| Identifiant ROGMINAL | Chare (c, l) | Usage et approximation |
| --- | --- | --- |
| player / knight / chevalier / guerrier | (8, 3) | Guerrier en armure blanche et rouge |
| mage | Hors grille : (121, 8, 8, 8) en pixels | Mage à capuche bleue ajouté à droite de `chare_static/chars.png` |
| slime | (4, 0) | Petite créature verte arrondie |
| goblin / gobelin | (0, 4) | Gobelin vert aux grandes oreilles |
| bat / chauve-souris | (6, 4) | Chauve-souris violette |
| skeleton / squelette / horde | (5, 0) | Squelette blanc |
| esprit | (4, 2) | Esprit blanc à grande tête |
| diable | (0, 5) | Créature violette à cornes |
| elite / boss | (0, 0) | Gardien rouge sur la carte et dans les combats de boss |
| dragon / dragonnet | (4, 4) | Dragon vert et rouge |
| merchant / marchand | (1, 0) | Silhouette brune encapuchonnée |
| enchanter / enchanteur | (5, 1) | Enchanteur blond en robe rouge et blanche |
| sage / sorcier | (4, 1) | Sorcier aux cheveux gris, donneur de sorts |
| casino | (2, 0) | Personnage doré de `asset to mob 2.png` |
| npc / healer | (0, 2) | Personnage en robe claire et rouge |
| contract | (1, 2) | Personnage brun |
| lore | (3, 2) | Personnage brun coiffé |
| icons | (7, 3) | Voyageur rouge et brun |
| trainer / recycler | (6, 3) | Personnage vert au bandeau rouge de `asset to mob 2.png` |
| guide | (3, 3) | Voyageur rouge |

Les dix associations annotées dans **`asset to mob.png`** font référence pour le mage, le guerrier, le squelette, l'esprit, le gobelin, le sorcier, l'enchanteur, le dragon, le diable et le boss. Les rôles absents de cette planche conservent leur association précédente. Ces noms sont des choix de l'utilisateur, pas des métadonnées de l'auteur du pack. Les portraits de dialogue reprennent le rôle du PNJ ; les invocations reprennent leur monstre et l'image rémanante copie la classe du joueur. Tous les monstres d'origine sont conservés. Les monstres ordinaires restent des rencontres cachées pendant l'exploration, conformément au rendu original ; leurs sprites apparaissent en combat. Les élites restent repérables sur les cases découvertes.

La référence fournie par l'utilisateur désigne le mage à capuche bleue ajouté
à droite de la grille de Chare : rectangle (121, 8, 8, 8) en pixels.
La carte, les portraits, la sélection de classe, le combat et l'image rémanante
du mage utilisent cette même source. Le guerrier garde son sprite précédent.

Les personnages sur la carte utilisent une interpolation de déplacement courte, des sautillements, un léger balancement et des phases d'écrasement/étirement. Ces phases sont fabriquées à partir du sprite natif de 8 px, puis agrandies à facteur entier et mises en cache ; aucune animation supplémentaire n'est prétendue présente dans Chare. Les ombres et anneaux dorés des PNJ proches/survolés sont dessinés par pygame.

## Terrain TOI

Rectangle source : **(8 × colonne, 8 × ligne, 8, 8)**. Le rendu choisit les bords à partir des voisins cardinaux, les angles rentrants à partir des paires de faces ouvertes, et les coins extérieurs par les diagonales. Le nouveau générateur graphique fournit 10 à 14 salles rectangulaires de tailles et positions variées sur 72 × 36 cases ; les anciennes cartes sauvegardées restent compatibles.

## Équipement Items

Les associations explicites de `rogminal/graphics/item_art.py` ont priorité sur
les familles de `Items.png`. Le pack Weapons remplace 34 associations existantes
et fournit 66 nouveaux objets ; les associations Items, Wizard et Warrior restantes
couvrent les équipements magiques, gemmes et consommables. Tous les packs gardent
leurs couleurs et transparences natives sous un voile de rareté animé.
Les noms sont normalisés, y compris les apostrophes et le
suffixe `+n` : renforcer un objet ne change pas sa silhouette. Statistiques,
effets et prix des objets existants restent identiques. Le nouveau catalogue
entre dans les mêmes tirages par rareté, sans changement de leurs probabilités.

Le pack Weapons utilise `001.png` à `120.png` dans l'ordre de la planche complète :
colonne `(numéro - 1) % 5`, ligne `(numéro - 1) // 5`. Chaque découpe a été comparée
pixel par pixel à son PNG individuel. Seule la planche complète est embarquée dans
l'exécutable ; les fichiers « Selected Version » sont des variantes de sélection.
Les cellules 26–30, 41, 46 et 93 sont écartées pour restaurer les visuels des
haches, bâtons et de la Faux des ombres. Les carquois (105, 109, 113, 117)
et arbalètes (107, 108, 111, 112, 115, 116, 119, 120) sont retirés du catalogue.
Les pioches sont des marteaux, le sprite 82 un trident, les sprites 88–92 et
94–95 des katanas et les sprites 99–103 des tonfas.
Le détail des 100 associations et statistiques figure dans
[CATALOGUE_REFRESH.md](docs/CATALOGUE_REFRESH.md).

| Pack / coordonnées | Attribution |
| --- | --- |
| Weapons, lignes 0–23, sélection corrigée | Épées, dagues, haches, boucliers, armes d'hast, masses, marteaux, katanas, tonfas et arcs |
| Items, cellules (8,0), (9,0), (10,0), (0,1) | Haches de bûcheron, de garde, du volcan et du conquérant restaurées |
| Items, cellules (2,3), (3,3), (7,2) | Bâtons de noisetier et de pèlerin ; Faux des ombres restaurés |
| Warrior, colonne 2, y = 3 | Hache équilibrée restaurée |
| Warrior, colonnes 0 / 2 / 3, y = 37 | Grenat/rubis rouges ; quartz/saphir/perle/diamant clairs ; opale/améthyste violets |
| Wizard, lignes 0–1 | Bâtons fendu, de veille, runique, de flux, archonte, sceptre astral et relique de l'oubli |
| Wizard, ligne 3, colonnes 0–1 | Codex fragmenté et grimoire ferré |
| Wizard, ligne 4 | Anneaux : soin en vert, concentration/éclair en bleu, feu en rouge, force en violet |
| Wizard, ligne 5 | Amulettes, pendentif, médaillon, talisman et sceau royal |
| Wizard, ligne 6, colonnes 1–3 | Sigils, broche et vêtements à capuche |
| Wizard, ligne 7 | Quatre fioles de mana, par puissance croissante |

Le HUD des effets temporaires réutilise ces pixels natifs, sans recoloration ni
icônes procédurales : sorts = parchemins Wizard ligne 2, selon leur rareté ;
fragments = rubis / saphir / améthyste / diamant Warrior à y = 37 ; bonus de potion
= fiole Wizard (2,7), rune de puissance = sigil Wizard (1,6), rune de vitalité
= pendentif Wizard (0,5). Les associations passent par les caches existants
`scroll` et `base_item` et sont identiques dans l'onglet Effets actifs.

La fiche Héros utilise une table par effet (`EFFECT_ART`) pour ses permanents,
objets et ressources magiques. Les gemmes de fragments gardent les associations
Warrior ci-dessus ; la durée utilise la gemme verte (colonne 1, y = 37).
Items fournit les boucliers défense/épines (5,1)/(8,1) et les bottes
esquive/lourdeur (5,4)/(9,4). Xevin Wizard fournit les bâtons, grimoires, amulettes,
anneaux et manteaux adaptés ; TOI fournit poison, potion, piège, cristal et
escalier. La fortune utilise les pièces Warrior. Une invocation affiche sa
créature native Chare (image rémanante : portrait de sa classe) ; sa recharge
reste représentée par le parchemin Wizard du tier du sort.
Les découpes explicites Items/Warrior passent par `AssetManager.atlas_icon`,
sans voile de rareté ni recoloration, avec cache et transparence d'origine.
`python tools/preview_character_hud.py` produit notamment la planche
`artifacts/character-effect-assets.png` ainsi que les vrais onglets de la fiche.

Les pièces Warrior servent aux piles d'or au sol : colonnes 1, 2 et 3 à y = 20,
rectangles 16 × 16, pour petite, moyenne et grosse pile. Le parchemin Wizard
de la ligne 2 représente le sort dans le grimoire, chez le marchand et à l'atelier :
colonnes 0 / 1 / 2 / 3 pour Commun / Rare / Épique / Légendaire. Les quatre sprites
virevoltent, oscillent et se resserrent légèrement pour évoquer le mouvement du papier.
Ces sprites gardent leurs couleurs et ne deviennent pas des équipements. Les rectangles
Warrior commencent à **y = 3 / 20 / 37**, et non à 0 / 16 / 32 : cela préserve
les manches des armes. Les autres coordonnées Wizard sont en cellules de 16 px.
`python tools/preview_asset_packs.py` produit les planches de contrôle dans
`artifacts/new-item-packs.png` et `artifacts/new-toi-biomes.png`.

Découpe native **(16 × colonne, 16 × ligne, 16, 16)**, transparente, mise à l'échelle au plus proche voisin dans les emplacements d'icônes existants. `AssetManager.base_item` choisit une association explicite, puis une famille d'après le nom français normalisé. Une empreinte stable du nom choisit la silhouette de secours ; le suffixe +n est ignoré pour conserver l'apparence lors d'un renforcement. Les couleurs natives et l'alpha sont conservés.

| Famille | Cellules Items (colonne, ligne) |
| --- | --- |
| Épées / lames / rapières | (0,0), (2..5,0), (8..9,2), (0,3) |
| Dagues / couteaux / griffes | (1,0), (1..2,2) |
| Haches | (8..10,0), (0..1,1) |
| Marteaux / masses | (2..4,1), (5,2) |
| Lances / épieux | (6..7,0), (1,3) |
| Bâtons / sceptres / reliques | (2..7,3) |
| Arcs | (10,1), (0,2) |
| Boucliers / targes / égides | (5..9,1) |
| Armures / cuirasses | (2,4), (7,4), (0,5), (4,5) |
| Capes / manteaux / voiles | (1,5) |
| Heaumes / chapeaux | (3,4), (8,4) |
| Couronnes | (4,4) |
| Bottes | (0,4), (5,4), (9,4), (2,5) |
| Cuissots | (1,4), (6,4), (10,4), (3,5) |
| Potions / fioles | (9..10,3) |
| Poudres | (6,5), (10,5) |

`AssetManager.item(..., phase=temps)` ajoute aux équipements un voile translucide
bleu (Rare), violet (Épique) ou doré (Légendaire), avec une bande diagonale mobile.
Les pixels transparents restent transparents et les contours sombres sont peu
teintés. Les objets communs gardent le rendu natif. Ce voile remplace l'ancienne
recoloration intégrale ; il est indépendant des runes et de leur cadre bleu.
Le cache d'animation est limité à 384 surfaces, avec 16 phases, sans hasard de jeu.
Les accessoires sans association dédiée gardent leur icône TOI ou de secours.

| Élément | Pierre | Crypte | Mousse |
| --- | --- | --- | --- |
| Bande horizontale, variantes disponibles | (1..4, 1) | (1..4, 8) | (1..4, 15) |
| Bande horizontale utilisée, nord **et sud** | (1..4, 1) | (1..4, 8) | (1..4, 15) |
| Bord gauche | (0, 2..3) | (0, 9..10) | (0, 16..17) |
| Bord droit | (5, 2..3) | (5, 9..10) | (5, 16..17) |
| Coin haut gauche / droit | (0, 1) / (5, 1) | (0, 8) / (5, 8) | (0, 15) / (5, 15) |
| Coin bas gauche / droit | (0, 4) / (5, 4) | (0, 11) / (5, 11) | (0, 18) / (5, 18) |
| Angles rentrants natifs disponibles | (1..4, 6) | (1..4, 13) | (1..4, 20) |
| Décor de sol utilisé | (1..4, 2) | (1..4, 9) | (1..4, 16) |

Les variantes `0/1/2/3` choisissent pierre/blanc gelé/mousse/ruine sèche dans
l'atlas original. La variante sèche désature les pixels verts de la mousse.
Les variantes **4/5/6** utilisent les mêmes lignes **1/8/15** dans le nouvel
atlas : terre cuite, ivoire et émeraude. Murs, coins, sols, rivières, ponts,
végétation et petits décors sélectionnent le même atlas ; l'alpha natif du
nouveau pack est conservé.

Chaque étage garde une palette cohérente pour ses salles et couloirs, avec
plusieurs motifs de dalles et de murs. Les huit biomes de `core/biomes.py`
alternent par profondeur : pierre, neige, jardins, lave, ruines, terre cuite,
ivoire, émeraude. Le biome enregistré prime sur cette rotation ; les anciennes
cartes gardent leur géométrie et leur biome connu. Le village conserve ses
bâtiments différenciés. Les portes sont superposées à une ouverture fixe.
Le cache de terrain inclut le biome pour refléter un changement de palette.

**Orientation vérifiée dans `map.tmx` et `map_preview.png` :** les murs horizontaux des deux côtés d'une pièce conservent la même perspective, dessus clair et face sombre vers le bas de l'écran. Les colonnes 1 à 4 varient leur texture sans miroir. Les coins sud sont les cellules natives `(0/5, ligne + 3)`. Les rangées **6/13/20** contiennent des raccords et des piliers ; elles ne forment pas un bord sud continu.

`WorldRenderer._wall_mask` examine les huit voisins, puis
`AssetManager.connected_wall` assemble les deux moitiés natives du mur.
Les faces verticales gauche et droite sont conservées indépendamment : murs
mitoyens fins, raccords en T et contacts diagonaux n'abandonnent plus une branche.
Les angles rentrants combinent le dessus horizontal et la face verticale
appropriée, sans retourner les textures ni modifier la grille de collision.
`python tools/preview_wall_connections.py` produit la comparaison
`artifacts/wall-connections-before-after.png` ; les tests couvrent les 256
voisinages possibles dans les sept palettes.

## Objets et décors TOI

| Usage | Cellule(s) |
| --- | --- |
| Coffre / trésor | (13, 1) |
| Clé normale / clé de boss | (11, 1) / (12, 1) |
| Escalier descendant, village compris | (22, 1) |
| Escalier montant | (21, 1), repère bleu supplémentaire pour la remontée |
| Porte normale / porte à verrou des coffres de boss | (21, 2) / (22, 2) |
| Autel / sanctuaire | (6, 8), cercle doré à centre bleu |
| Accessoire / anneau générique | (17, 1) |
| Caisse en bois des trouvailles | (15, 7) |
| Potion rouge utilisée | (17, 8) |
| Potion bleue utilisée | (21, 8) |
| Poison / potion verte | (19, 7) |
| Toutes les potions disponibles | (17..22, 7..8) |
| Épée | (17, 10) |
| Épée de feu | (18, 10) |
| Arc | (19, 10) |
| Projectile / boomerang / bâton | (20, 10) / (21, 10) / (22, 10) |
| Fragment générique / givre | (11, 11) / (10, 11) |
| Toile d'araignée | (1, 5) |
| Plante / icône d'arbre (cime seule) | (8, 11) / (6, 15) |
| Segment de rivière / pont de planches utilisés | (7, 2) / (7, 3) |
| Panneau adjacent à l'escalier suivant | (20, 1) pointe à gauche ; symétrie horizontale pour la droite ; flèche verticale adaptée sans tourner le poteau |

La table indique les découpes accessibles au client ; tous les objets ne sont pas systématiquement placés sur chaque carte. Les icônes d'inventaire sont génériques par famille : arme, arc/bâton selon le nom, armure procédurale, anneau pour accessoire, potion rouge ou bleue et livre de secours. Les consommables ayant un champ `effect` passent par l'icône de potion, y compris les fragments consommables ; les alias de fragments distincts restent disponibles dans l'atlas.

Les décors suivants utilisent des rectangles de plusieurs cellules lorsque nécessaire :

| Décoration | Rectangle en pixels | Placement actuel |
| --- | --- | --- |
| Arbre entier, cime et tronc | (48, 120, 8, 16) | Village et étages végétalisés |
| Mare bleue | (80, 24, 24, 24) | Sur une zone libre de 3 × 3 cases |
| Lave | (104, 24, 24, 24) | Ruines volcaniques uniquement |
| Glace | (128, 24, 24, 24) | Étages de neige uniquement |
| Mare moussue | (80, 48, 24, 32) | Découpe disponible, non placée automatiquement |
| Mousse basse | (24, 24, 8, 8) | Découpe disponible |
| Herbe | (24, 32, 8, 8) | Placement déterministe |
| Arbuste | (64, 88, 8, 8) | Placement déterministe |
| Pierre / pierre ciselée | (8, 24, 8, 8) / (16, 88, 8, 8) | Variantes selon la salle |
| Gravats / sang / toile | (24, 16, 8, 8) / (64, 40, 8, 8) / (8, 40, 8, 8) | Variantes selon la salle |

Les décors sont **passables**, déterministes et évitent les points d'intérêt. Arbres, herbes, mousse et arbustes sont concentrés dans le village et les jardins ; les autres biomes n'utilisent aucune végétation. Les ruines sèches et la pierre nue n'ont ni mares ni rivières. Les cours d'eau utilisent TOI (7,2), avec un pont (7,3). Les bassins de lave utilisent le rectangle natif (104,24,24,24) ; leurs neuf cases correspondent exactement aux zones de dégâts persistantes, à raison de 1 PV par pas. Un seul panneau fléché par étage indique un pas réel vers l'escalier suivant, sans rotation du poteau ; le village possède son panneau adjacent à la descente. Son placement est mis en cache et respecte le brouillard. Les plaques décoratives `rubble_small` (19,1) et `carved_stone` (2,11) ne sont plus placées. Brume et rayons sont dessinés à faible opacité, sans consommation de hasard de gameplay.

## Événements de salle — référence `asset to event.png`

Les sources, pièges et traces utilisent les cases natives 8 × 8 de
`toi/tileset.png` (colonne et ligne à partir de zéro). La révision de la référence
remplace la bourse TOI par les trois piles Warrior décrites ci-dessus.

| Rôle | Case TOI | Comportement |
| --- | --- | --- |
| Or au sol | Warrior, colonnes 1–3, y = 20 (16 × 16) | Trois tailles ; sautillent puis disparaissent au ramassage |
| Source claire | (21, 3) | Neuf points verts ; soin au passage |
| Source épuisée | (21, 4) | Neuf points sombres ; aucun effet supplémentaire |
| Source de mana | (22, 3) | Sprite bleu à droite de la source claire ; restaure 2 mana |
| Source de mana épuisée | (22, 4) | Sprite sous la source bleue ; état vide persistant |
| Piège actif | (7, 5) | Pointes claires ; caché tant qu'il n'est pas repéré |
| Piège épuisé | (6, 5) | Socles bruns ; inoffensif après déclenchement |
| Sang | (8, 5) | Couche persistante avec apparition de 0,35 seconde ; ne recouvre aucun décor |

Les vingt armes de `core/equipment.py` utilisent explicitement leurs cellules
16 × 16 de `Items.png`, sans recoloration. L'arme équipée est affichée en main
uniquement en combat ; ses icônes restent disponibles dans les listes d'objets.

Les objets sont dessinés au-dessus du terrain et sous le brouillard. Un piège
caché ne produit ni sprite ni infobulle. Les décors évitent toutes
les positions d'événements, même celles des pièges cachés.

Les salles utilisent aussi les dalles (2, 2) et (3, 2), les
petits cailloux (4, 4), les toiles (1, 5), les cristaux (10, 11) et (11, 11), les
dalles moussues (3, 16), les roseaux (4, 17) et les torches murales (10, 1).
Ces petits motifs sont composés par salle et par biome une seule fois dans le
terrain mis en cache, sans tirage aléatoire de gameplay.

## Interface Dungeon UI

`rogminal/ui/skin.py` charge `dungeonui.v1.png` une seule fois. Les coins et les
bordures complets sont assemblés en neuf zones ; les segments sont répétés à leur
résolution native, jamais étirés. Le centre reçoit le fond du panneau.

| Usage | Rectangle source (x, y, largeur, hauteur) |
| --- | --- |
| Fenêtres et cases carrées, coins de 7 px | (24, 72, 24, 24) |
| Panneaux compacts à barre supérieure | (64, 40, 40, 24) |
| Boutons et bandeaux fins | (24, 120, 23, 9) |
| Bijou central, rouge / vert / or / bleu | (16 + 8 × couleur, 24, 8, 8) |
| Trois bijoux des fenêtres à onglets | (64 + 8 × couleur, 24, 8, 8) |

Les bijoux sont posés séparément, à taille fixe. Les fenêtres à onglets du sac,
du grimoire et des enchantements utilisent trois bijoux ; les autres grandes
fenêtres utilisent un bijou central. `UI.frame` met en cache les dimensions, le
style, la couleur du bijou et l'opacité. Les boutons ont des états normal,
sélectionné et désactivé, ainsi que des libellés centrés. Les lignes de listes
gardent un habillage plus léger et leur alignement à gauche.

Les six commandes de combat tiennent sur une seule rangée centrée, dans un panneau
bas de 76 px de haut. Leur largeur s'adapte au libellé (minimum 76 px) et leur
hauteur reste de 28 px. Tous les boutons utilisent le fond anthracite commun à
l'interface, une bordure bronze fine issue du petit bouton de l'atlas et une
ombre discrète, sans couleur par action ni ornements latéraux.
Chaque action en blanc est accompagnée d'une petite touche visible : 1, 2, 3, 4,
F ou Q. Les faces sont mises en cache par taille et état ; le survol et
le focus éclaircissent le fond et la bordure. L'infobulle conserve les détails.
Les deux dernières informations du combat sont centrées sous les boutons, derrière
un séparateur discret. `Presentation.combat_logs` ne contient que l'affrontement
en cours : il est réinitialisé lors d'un nouveau monstre ou du retour à la carte,
mais pas à chaque tour ni à l'ouverture d'un sous-menu. Le journal global est
conservé. Les touches et les valeurs de commande restent celles du moteur.
`python tools/preview_ui_skin.py` produit
les écrans réels dans `artifacts/ui-*.png` avec des sauvegardes temporaires.

Les exemples de panneaux, cartes, cœurs, barres, petits pictogrammes et alphabet visibles dans le PNG ont été inspectés. Ils ne sont pas tous découpés ni utilisés : le jeu conserve notamment ses barres pygame et ses icônes TOI/Chare. Si le PNG manque, les rectangles, fonds et bordures pygame continuent d'afficher une interface utilisable. La page de 0x72 identifie cette interface sous CC0, comme indiqué dans les crédits.

## Graphismes générés par le client et police

Armure, livre/grimoire, cœur et losange de secours : dessins géométriques 8 × 8 centralisés dans `AssetManager._placeholder`. Fonds, bordures de secours, barres, curseurs, anneaux d'interaction, effets et particules : tracés pygame. Les cadres décoratifs utilisent désormais Dungeon UI. Les effets combinent les formes trait/orbe/nova et les couleurs braise/givre/vide/stellaire ; ils ne reposent pas sur des spritesheets supplémentaires. Aucun asset n'a été téléchargé pendant cette migration.

**Corps, HUD et interfaces :** `font(size)` utilise une monospace classique installée sur le système, recherchée parmi Consolas, DejaVu Sans Mono, Courier New et monospace, puis la police pygame si nécessaire. La taille reste la taille nominale demandée ; aucun agrandissement automatique de DungeonFont n'est appliqué aux textes courants. Les textes sont rendus sans antialiasing. Aucune police système n'est copiée ni redistribuée par le projet.

**Logo du titre :** `display_font(size)` utilise `DungeonFont.ttf`, avec repli sur `font(size)` si le fichier est absent. Cette police décorative est volontairement réservée au logo ; elle ne remplace pas les descriptions, nombres du HUD ou libellés de boutons.

Métadonnées lues directement dans la table TrueType `name` de `DungeonFont.ttf` :

| Champ | Valeur intégrée au fichier |
| --- | --- |
| Famille (name ID 1) | DungeonFont |
| Style (name ID 2) | Regular |
| Version (name ID 5) | Version 1.1 |
| Designer (name ID 9) | 0x72 and vrtxrry |
| Licence (name ID 13) | CC0 |
| URL de licence (name ID 14) | https://creativecommons.org/share-your-work/public-domain/cc0/ |

Cette mention **CC0 concerne le fichier de police** ; elle n'est pas étendue à `dungeonui.v1.png`, TOI ou Chare. Les dossiers `assets/audio/music/` et `assets/audio/sfx/` sont préparés mais ne contiennent aucun son fourni. `AudioManager` accepte des fichiers locaux optionnels et reste silencieux en leur absence.
