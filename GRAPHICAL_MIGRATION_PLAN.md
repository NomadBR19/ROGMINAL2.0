# ROGMINAL — plan de migration graphique

Ce document décrit la version de développement. Les planches et les licences de la version publique figurent dans les [crédits](CREDITS.md).

## Audit préalable (29 septembre 2026)

Le dépôt initial comporte `rpg_roguelike_terminal.py` (6 704 lignes), cinq PNG et deux fichiers Tiled. Aucun package, configuration, sauvegarde ni historique Git n'est présent. Python 3.11.9 est installé. Le jeu terminal a été lancé jusqu'au village puis quitté avec une entrée simulée ; sa suite `python rpg_roguelike_terminal.py --test` passe avant modification.

Le monolithe contient les données d'équilibrage et de contenu, Character/Player, objets nommés immuables, consommables, sorts, quêtes, génération Floor/VillageFloor, puis services de gameplay imbriqués avec `input`, `print`, ANSI, `sleep` et interfaces textuelles. La génération 48×20 creuse des pièces reliées par couloirs en L ; elle est conservée. La visibilité est un diamant sans occlusion, les points d'intérêt découverts sont mémorisés.

## Systèmes à préserver

- Village du Seuil, choix Guerrier/Mage, didacticiel, soins/rations, contrats, mentor, casino déverrouillable, checkpoints et retours au village.
- Équipement arme/armure/accessoire, raretés et malédictions, tous les effets spéciaux, progression XP, statistiques et difficulté.
- Sacs séparés, piles de consommables, fragments convertis par cinq en bonus permanents, recyclage et reliquats.
- Boutiques : stocks, prix, vente, clés, parchemins, limites d'accès et second accès payant.
- Portes normales/de boss, clés, trésors à trois choix (QUATRE pour un boss), élites tous les cinq étages.
- Rencontres probabilistes, événements de déplacement, butin et auto-complétion des quêtes.
- Combat au tour par tour, spéciale à coût PV, défense, fuite, consommable gratuit limité par tour, critiques, poison, régénération, épines, vol de vie, récompenses.
- 24 sorts, emplacements par étage, favoris et ordre, bonus d'exploration et translocation, invocations persistantes, horde et recharges.
- Casino : amélioration avec casse, caps Commun 0 / Rare 1 / Épique 2 / Légendaire illimité, protection des objets maudits par fragment.
- Autels et pactes avec statistiques dynamiques.

Les sorts personnalisés FORME + ESSENCE, l'enchanteur et la sauvegarde n'existent pas dans le fichier fourni. Ils seront des extensions distinctes, documentées, sans remplacer les sorts/fragments natifs. Le donjon est infini : l'écran victoire clôt un combat, sans imposer de fin de campagne.

## Architecture cible

- `rogminal/core/rules.py` : règles et contenu extraits du monolithe ; aucune dépendance pygame, aucune lecture terminal ni temporisation bloquante.
- `rogminal/core/protocol.py` et `engine.py` : requêtes de décisions explicites et événements ; coroutines pilotées à chaque action. Les formules existantes restent intactes. Le texte narratif est une donnée, jamais un framebuffer terminal.
- `rogminal/core/save.py` : JSON versionné et écrit atomiquement, état du joueur, étages visités, quêtes, ensembles/coordonnées et état du hasard.
- `rogminal/graphics/` : AssetManager, caméra, surfaces de carte en cache, pixel art 8×8 agrandi sans interpolation, fog à trois états, effets et audio facultatif.
- `rogminal/ui/` : widgets et écrans utilisant directement les objets du domaine (inventaire, boutique, trésor, combat, grimoire), boutons clavier/souris et dialogues.
- `main.py` : lancement direct du client pygame-ce ; framebuffer 640×360, upscale entier et letterboxing, fenêtre/redimensionnement/plein écran.
- `tests/` : baseline de règles, persistance, parcours d'interactions et rendu avec pilote SDL dummy.

L'extraction mécanique est conservée dans un outil interne pour rendre vérifiable la provenance des règles. Les services deviennent suspendables aux décisions plutôt que bloquants. L'ancienne version est conservée comme référence de non-régression.

## Assets inspectés

TOI : `tileset.png` 192×176, 24×22 cases de 8×8 ; `tileset.tsx` annonce 768 cases à tort (528 disponibles). `map.tmx`, `tileset_preview.png`, `map_preview.png` servent de référence visuelle. Chare : `chars.png` 120×84, sprites 8×8 sur une grille de pas 12, origine (8,8), 9×6 ; `chars_preview.png` est une preview agrandie. Pas d'animation, police ou audio fourni. Aucune licence jointe : attribution egordorichev indiquée par le brief, droits de redistribution à vérifier avant distribution publique. Voir `ASSET_MAPPING.md` et `TODO_ASSETS.md` pour le mapping final.

## Milestones et validation

1. Prototype : extraction core, fenêtre, tiles, caméra, déplacement, fog. Lancer et vérifier ; tests et commit.
2. Exploration : points d'intérêt, portes, village, événements, transitions. Parcours et commit.
3. UI : HUD, inventaire, marchand, personnage, journal, dialogues/tooltips. Parcours et commit.
4. Combat : scène dédiée, actions et animations, consommables, fuite/loot. Tests de règles et commit.
5. Magie : grimoire/favoris, invocations, effets, sorts façonnés et enchanteur. Tests et commit.
6. Finition : titre/options persistantes, sauvegarde JSON, particules/audio optionnel, documentation et préparation PyInstaller. Tests complets, captures et commit.

Les jalons seront validés dans cet ordre. La préparation indépendante des assets/tests peut être parallèle. Les parcours automatisés SDL sont distingués d'une vérification visuelle de captures ; aucun test manuel humain n'est revendiqué.

## Risques de régression

Points principaux : consommation des tours/emplacements, callbacks imbriqués, retours vers le village, limites boutiques, suppression de coffre après sélection/abandon, conversion de fragments, ensembles et clés de dictionnaire après JSON, continuité du hasard. Contrôler tous les chemins de saisie pour éliminer les commandes textuelles obligatoires.

Anomalies initiales à couvrir si corrigées : pièges mortels sans transition mort immédiate, affichage du bonus greed après crédit de l'or, booléens multipliés lors d'une amélioration, piles de fragments normalisées pendant une insertion multiple. Les corrections doivent être isolées et documentées.

Git n'est pas installé dans PATH et le dossier n'est pas encore un dépôt. Utiliser une implémentation Git locale (Dulwich) pour créer les commits demandés sans modifier la configuration système.

## Évolution du périmètre après les premiers essais

L'audit ci-dessus décrit les engagements initiaux. Les demandes suivantes ont
explicitement étendu le périmètre : simplification des boutiques et piles,
nouvelle construction des étages, interfaces plus discrètes, favoris unifiés,
PNJ accessibles avec E, choix de classe avant le village et enchanteur distinct.
Les adaptations sont décrites dans `GAMEPLAY_CHANGES.md` ; les 27 demandes
détaillées sont classées et suivies dans `todo.txt`. Le monolithe initial et
`Floor(depth)` restent disponibles pour les comparaisons ; la campagne utilise
`Floor(depth, graphical=True)`.

Les six jalons sont implémentés. La finition comprend également l'exécutable
PyInstaller et les contrôles SDL réels et simulés ; les captures sont conservées
dans `artifacts/`, hors historique Git.
