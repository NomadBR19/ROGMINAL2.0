# Catalogue, parchemins et personnages — octobre 2026

Ce document décrit la version de développement. Les planches et les licences de la version publique figurent dans les [crédits](../CREDITS.md).

Après correction des silhouettes, le pack « Weapons Asset 16x16 » couvre
100 objets : 34 associations existantes et 66 nouveaux objets. Les statistiques des objets
existants, leurs runes et leurs renforcements sont conservés, y compris lors
du chargement d'une sauvegarde. Les nouveaux objets utilisent les mêmes
chemins de butin, coffres, boutique, casino et catalogue de débogage.

Les ajouts sont des alternatives dans les fourchettes actuelles : attaque
2–3 / 4–5 / 6–7 / 8–9 pour Commun / Rare / Épique / Légendaire, avec davantage
de critique sur les armes légères. Les carquois et arbalètes sont retirés.
Le choix de rareté précède celui de l'objet ; agrandir le catalogue ne change
donc pas les chances d'obtenir un rare, épique ou légendaire.

Les cinq pioches sont renommées en marteaux, la Hachette du pisteur devient
Trident du pisteur, sept lances/faux deviennent des katanas et les cinq
boomerangs deviennent des tonfas. Leurs statistiques restent identiques.
Les quatre haches de bûcheron, de garde, du volcan et du conquérant, ainsi que
les bâtons de noisetier et de pèlerin, reprennent leurs cellules `Items.png`.
La Hache équilibrée reprend son sprite Warrior et la Faux des ombres son
sprite `Items.png`, au lieu des silhouettes incorrectes du nouveau pack.

À la reprise, les anciens noms sont corrigés dans le sac, l'équipement porté
et les stocks marchands. Les carquois déjà possédés deviennent des anneaux
de même rareté, les arbalètes des arcs de même rareté. Emplacement, statistiques,
runes, marqueur casino et suffixe +n sont conservés. Aucune sauvegarde locale
n'est réécrite par les outils de vérification ; la conversion intervient dans
le jeu au chargement. Les stocks nouvellement générés excluent ces objets.

Les équipements conservent leurs pixels d'origine sous un voile translucide
animé bleu, violet ou doré selon leur rareté. L'effet est visible dans le sac,
les boutiques, les coffres, le casino, le combat et les ateliers. Il est
indépendant de l'enchantement. Les parchemins du grimoire, du marchand et de
l'atelier utilisent les quatre sprites Wizard de la ligne 2, avec une animation
de flottement et de rotation légère.

Le casino utilise le personnage Chare (2, 0) et le recycleur (6, 3), conformément
à « asset to mob 2.png ». Les portraits et les sprites de la carte partagent
ces associations.

`python tools/preview_catalogue_refresh.py` produit des aperçus dans `artifacts/`
en utilisant un répertoire temporaire, sans toucher à la sauvegarde du joueur.

- Casino : dix tirages (`artifacts/casino-ten.gif`)
- Parchemins et voiles animés (`artifacts/rarity-scrolls.gif`)
- Planche des 100 objets du pack (`artifacts/weapon-catalogue.png`)
- Anciens visuels restaurés (`artifacts/weapons-restored.png`)
- PNJ corrigés (`artifacts/npc-update.png`)

## Associations et statistiques

Les numéros correspondent aux fichiers individuels et à leur cellule dans la
planche complète. Les caractéristiques indiquées sont celles des objets de base,
avant runes et renforcement. « Existant » signifie que seule son image change.

| Sprite | Objet | Rareté | Emplacement | ATK | PV | DEF | Critique | Statut |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 001 | Épée rouillée | Commun | weapon | 2 | 0 | 0 | 0% | Existant |
| 002 | Épée équilibrée | Rare | weapon | 5 | 0 | 0 | 2% | Existant |
| 003 | Épée large | Rare | weapon | 6 | 0 | 0 | 1% | Existant |
| 004 | Tranche-soleil | Légendaire | weapon | 9 | 0 | 0 | 1% | Existant |
| 005 | Épée de chaos | Légendaire | weapon | 7 | 0 | 0 | 0% | Existant |
| 006 | Lame courte | Commun | weapon | 2 | 0 | 0 | 2% | Existant |
| 007 | Épée de garnison | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 008 | Épée maîtresse | Légendaire | weapon | 8 | 0 | 0 | 4% | Existant |
| 009 | Épée des millénaires | Légendaire | weapon | 10 | 0 | 0 | 3% | Existant |
| 010 | Lame vampirique | Épique | weapon | 5 | 0 | 0 | 0% | Existant |
| 011 | Sabre de cuivre | Commun | weapon | 2 | 0 | 0 | 2% | Nouveau |
| 012 | Sabre de duel | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 013 | Sabre des brumes | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 014 | Lame des sables | Épique | weapon | 6 | 0 | 0 | 7% | Existant |
| 015 | Lame hurlante | Légendaire | weapon | 7 | 0 | 0 | 6% | Existant |
| 016 | Couteau émoussé | Commun | weapon | 2 | 0 | 0 | 0% | Existant |
| 017 | Dague de rôdeur | Rare | weapon | 4 | 0 | 0 | 7% | Existant |
| 018 | Dague d’argent | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 019 | Dague du couchant | Épique | weapon | 6 | 0 | 0 | 5% | Nouveau |
| 020 | Dague de braise | Épique | weapon | 6 | 0 | 0 | 5% | Nouveau |
| 021 | Rapière fine | Rare | weapon | 5 | 0 | 0 | 3% | Existant |
| 022 | Estoc de cuivre | Commun | weapon | 2 | 0 | 0 | 2% | Nouveau |
| 023 | Estoc d’acier | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 024 | Estoc de l’aube | Épique | weapon | 6 | 0 | 0 | 5% | Nouveau |
| 025 | Estoc royal | Légendaire | weapon | 8 | 0 | 0 | 6% | Nouveau |
| 031 | Hachette de cuivre | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 032 | Hache des brumes | Rare | weapon | 5 | 0 | 0 | 4% | Existant |
| 033 | Hachette de mercenaire | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 034 | Hache de sentinelle | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 035 | Hache du roi de cendre | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 036 | Bouclier bois | Commun | armor | 0 | 4 | 2 | 0% | Existant |
| 037 | Bouclier rond | Rare | armor | 0 | 9 | 3 | 0% | Existant |
| 038 | Bouclier cabossé | Commun | armor | 0 | 6 | 2 | 0% | Existant |
| 039 | Targe nervurée | Rare | armor | 0 | 8 | 4 | 0% | Existant |
| 040 | Bouclier solaire | Épique | armor | 0 | 8 | 7 | 0% | Existant |
| 042 | Épieu paysan | Commun | weapon | 3 | 0 | 0 | 0% | Existant |
| 043 | Lance de patrouille | Rare | weapon | 5 | 0 | 0 | 3% | Existant |
| 044 | Lance du veilleur | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 045 | Lance du brasier | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 047 | Pique d’acier | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 048 | Fourche de fer | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 049 | Trident des marées | Épique | weapon | 7 | 0 | 0 | 5% | Existant |
| 050 | Trident solaire | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 051 | Marteau de mineur | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 052 | Marteau d’acier | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 053 | Marteau de la carrière | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 054 | Marteau des profondeurs | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 055 | Marteau du cœur ardent | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 056 | Masse de bronze | Commun | weapon | 3 | 0 | 0 | 0% | Existant |
| 057 | Massue cloutée | Rare | weapon | 6 | 0 | 0 | 0% | Existant |
| 058 | Masse de sentinelle | Rare | weapon | 6 | 0 | 0 | 0% | Existant |
| 059 | Masse du crépuscule | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 060 | Masse du brasier royal | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 061 | Massette légère | Commun | weapon | 2 | 0 | 0 | 0% | Existant |
| 062 | Marteau de forge | Rare | weapon | 6 | 0 | 0 | 0% | Existant |
| 063 | Marteau tellurique | Épique | weapon | 7 | 0 | 0 | 0% | Existant |
| 064 | Marteau des rois | Légendaire | weapon | 10 | 0 | 0 | 0% | Existant |
| 065 | Marteau incandescent | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 066 | Hallebarde de milice | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 067 | Hallebarde de garde | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 068 | Hallebarde du rempart | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 069 | Hallebarde de l’aube | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 070 | Hallebarde impériale | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 071 | Morgenstern de cuivre | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 072 | Morgenstern de fer | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 073 | Morgenstern d’acier | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 074 | Morgenstern solaire | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 075 | Morgenstern du jugement | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 076 | Dague de cuivre | Commun | weapon | 2 | 0 | 0 | 3% | Existant |
| 077 | Épée du vent | Épique | weapon | 6 | 0 | 0 | 5% | Existant |
| 078 | Épée polaire | Épique | weapon | 6 | 0 | 0 | 4% | Existant |
| 079 | Lame du soleil couchant | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 080 | Épée tempête | Épique | weapon | 7 | 0 | 0 | 5% | Existant |
| 081 | Couperet de cuisine | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 082 | Trident du pisteur | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 083 | Gourdin de chêne | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 084 | Sabre de corsaire | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 085 | Lame ébréchée | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 086 | Kriss doré | Épique | weapon | 6 | 0 | 0 | 5% | Nouveau |
| 087 | Kriss de rubis | Légendaire | weapon | 8 | 0 | 0 | 6% | Nouveau |
| 088 | Katana de chasse | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 089 | Katana de fer | Rare | weapon | 5 | 0 | 0 | 1% | Nouveau |
| 090 | Katana doré | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 091 | Katana de corail | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 092 | Katana du moissonneur | Commun | weapon | 3 | 0 | 0 | 0% | Nouveau |
| 094 | Katana de l’aube | Épique | weapon | 7 | 0 | 0 | 2% | Nouveau |
| 095 | Katana du dernier soleil | Légendaire | weapon | 9 | 0 | 0 | 2% | Nouveau |
| 096 | Javelot d’acier | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 097 | Javelot de chasse | Commun | weapon | 2 | 0 | 0 | 2% | Nouveau |
| 098 | Javelot de cuivre | Commun | weapon | 2 | 0 | 0 | 2% | Nouveau |
| 099 | Tonfa de chêne | Commun | weapon | 2 | 0 | 0 | 2% | Nouveau |
| 100 | Tonfa de fer | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 101 | Tonfa d’os | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 102 | Tonfa solaire | Épique | weapon | 6 | 0 | 0 | 5% | Nouveau |
| 103 | Tonfa du phénix | Légendaire | weapon | 8 | 0 | 0 | 6% | Nouveau |
| 104 | Arc de chasse | Commun | weapon | 2 | 0 | 0 | 2% | Nouveau |
| 106 | Arc renforcé | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 110 | Arc de guerre | Rare | weapon | 4 | 0 | 0 | 4% | Nouveau |
| 114 | Arc du soleil | Épique | weapon | 6 | 0 | 0 | 5% | Nouveau |
| 118 | Arc du phénix | Légendaire | weapon | 8 | 0 | 0 | 6% | Nouveau |
