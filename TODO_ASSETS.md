# Assets à compléter

Le jeu utilise les packs fournis et des alternatives centralisées ; ces manques n'empêchent pas son exécution.

- [x] **Toi, Chare et DungeonUI** figurent dans les [crédits de cette édition](CREDITS.md), avec les pages des auteurs et leurs licences.
- [x] **Police décorative fournie :** `DungeonFont.ttf`, famille DungeonFont, version 1.1, designers « 0x72 and vrtxrry », mention CC0 intégrée dans sa table `name`. Utilisée uniquement pour le logo du titre.
- [x] **Cadres d'interface :** `dungeonui.v1.png` (506 × 396), cadre source (16, 40, 40, 24), bordures de 4 px assemblées en neuf zones ; rectangles pygame de secours si le fichier manque.
- [x] **Dragonnet :** Chare (4, 4), choisi par l'utilisateur dans `asset to mob.png`.
- [x] **Esprit :** Chare (4, 2), choisi par l'utilisateur dans `asset to mob.png`.
- [ ] **Portraits de PNJ et personnages :** actuellement agrandissement entier des petits sprites, sans portrait séparé.
- [ ] **Directions et animations dessinées de personnages :** aucun cycle de marche/attaque/mort dans Chare statique. Actuellement interpolation, sautillements, balancement, écrasement/étirement au pixel près et effets pygame ; les spritesheets dessinées restent une amélioration possible.
- [x] **Armes et armures par famille :** `Items.png`, complété par les associations natives des packs Warrior et Wizard ; accessoires sans équivalent encore génériques.
- [x] **Parchemins du grimoire :** quatre sprites Wizard selon la rareté, virevoltant dans le grimoire, chez le marchand et à l'atelier. Des icônes propres à chaque sort restent une amélioration possible.
- [x] **Fragments :** gemmes Warrior rouges, claires ou violettes attribuées aux huit fragments existants ; plus d'icône de potion générique pour ces objets.
- [x] **Clés normales et clés de boss :** clés TOI grise (11, 1) et dorée (12, 1), distinctes dans le HUD.
- [ ] **Sanctuaire/autel et casino :** décors dédiés. Actuel : autel TOI et personnage doré Chare (2, 0), selon `asset to mob 2.png`.
- [ ] **Coffres de boss et trésors spéciaux :** variantes dédiées. Actuel : coffre TOI et cadre de couleur.
- [x] **Packs Warrior et Wizard :** 52 objets associés aux armes, bâtons, anneaux, amulettes, livres, capuches, sigils, gemmes et fioles natifs. Les équipements sans équivalent gardent leurs assets précédents.
- [x] **Or, pièges et sources :** trois piles d'or Warrior selon la référence mise à jour ; pièges et sources TOI avec états actifs/épuisés. Le parchemin Wizard illustre le sort vendu chez le marchand.
- [x] **Révision asset to event :** autel (6,8), escalier descendant (22,1), y compris au village ; sang (8,5) animé à l'apparition et préservant les décors.
- [x] **Armes Items.png :** vingt nouveaux équipements lootables, sprites natifs explicites, arme portée uniquement en combat ; brassards d'acier retirés.
- [x] **Weapons Asset 16x16 :** sélection corrigée de 100 sprites ; 34 associations existantes et 66 nouveaux équipements. Haches/bâtons restaurés, marteaux/trident/katanas/tonfas renommés, carquois et arbalètes retirés. Conversion des anciens objets sans perte de bonus. Planche complète embarquée dans l'exécutable.
- [x] **Voile de rareté :** couleurs natives préservées sous un voile translucide animé bleu, violet ou doré ; ancienne recoloration remplacée.
- [x] **Révision asset to mob 2 :** casino doré (2, 0) et recycleur vert au bandeau rouge (6, 3), sur la carte et dans les portraits.
- [x] **Variante TOI fournie :** terre cuite, ivoire et émeraude ajoutés aux cinq biomes existants ; murs, sols et décors assortis, sans changement de géométrie.
- [x] **Décor existant exploité :** arbres, mares, rivière et pont, herbes, dalles brisées, gravats, toiles, tonneaux, torches, cristaux et roseaux TOI ; motifs par salle et biome, déterministes et passables, évitant les événements.
- [x] **Panneaux TOI :** un seul panneau fléché adjacent à la descente, horizontal ou vertical avec poteau droit. Décors de plaques sans direction retirés (`rubble_small`, `carved_stone`).
- [ ] **Police de corps embarquée facultative :** le HUD et les interfaces utilisent volontairement une monospace classique système, puis pygame en repli, pour leur lisibilité. Fournir une police de corps avec licence vérifiée seulement si une apparence identique sur tous les systèmes est nécessaire ; ne pas copier une police système sans droits établis.
- [ ] **Audio musique :** aucune piste fournie. Ajouter seulement avec licence et crédits vérifiés.
- [ ] **Audio effets :** déplacement, attaque, dégâts, critique, sort, potion, achat, coffre, niveau et escalier ; aucun fichier fourni. Le client reste silencieux en leur absence.

Les substitutions sont définies dans `rogminal/graphics/assets.py` ; les coordonnées et la provenance sont documentées dans `ASSET_MAPPING.md`.
