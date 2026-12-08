# Sorts façonnés : extension explicite

Le monolithe fourni possède 24 sorts et des fragments, mais aucun système de
sorts personnalisés. `rogminal/core/magic.py` ajoute douze recettes déterministes
et laisse le catalogue, les tables de loot et les formules des sorts natifs
intacts.

| Forme | Rareté | Fragments | Emplacements par lancer |
| --- | --- | --- | --- |
| Trait | Rare | 1 | 1 |
| Orbe | Épique | 2 | 2 |
| Nova | Légendaire | 3 | 3 |

| Essence | Fragments natifs acceptés | Effet |
| --- | --- | --- |
| Braise | Grenat / rubis (`frag_atk_pct`) | Dégâts magiques renforcés |
| Givre | Quartz / saphir (`frag_def_pct`) | Dégâts et diminution d'ATK pendant 2 tours |
| Vide | Opale / améthyste (`frag_spell_pct`) | Dégâts et diminution de DEF pendant 2 tours |
| Stellaire | Perle / diamant (`frag_crit_flat`) | Dégâts et petit soin |

Les disponibilités additionnent les raretés d'une même famille. Le façonnage
consomme d'abord les fragments communs, puis les plus rares. Les bonus permanents
s'obtiennent séparément chez l'enchanteur, à un coût de 5, 6, 7… fragments
identiques, croissant après chaque bonus. Le façonnage conserve ses coûts de
1 à 3 fragments ; il ne déclenche aucune conversion, ne modifie pas le compteur
des bonus permanents et n'ajoute pas le buff temporaire du fragment consommé.

L'atelier graphique est accessible auprès de l'enchanteur distinct du village.
Le maître d'armes se consacre au recyclage. Fabriquer un premier sort débloque
volontairement le grimoire, y compris pour un guerrier. Le sort est ajouté à
`spell_scrolls` avec un identifiant stable `crafted_<forme>_<essence>` ; ses
métadonnées sont enregistrées dans `custom_spells`. Les favoris, l'ordre du
grimoire et la sauvegarde utilisent les mêmes services que les sorts natifs.

La prévisualisation ne modifie ni le joueur ni l'état du hasard. Une recette
inconnue, des fragments insuffisants ou un sort déjà appris ne débitent rien.
En combat, l'effet utilise les formules natives, le multiplicateur de fragments
et le critique à 1,65. Les champs de debuff sont ceux du combat existant. Le
service natif `_cast_combat_spell` valide et paie les emplacements une seule
fois, après application réussie de l'effet ; `magic.cast` ne les paie jamais.

`tests/test_magic.py` couvre recettes, transactions, effets, coûts,
prévisualisation, favoris et reprise après sauvegarde.

`services.open_enchanter` fournit aussi un parcours autonome de décisions pour
concevoir un sort. `services.enchant_equipment` réemploie le renforcement natif
du casino avec confirmation de coût/risque, protection des objets maudits et
résultat explicite. Aucun service d'enchantement distinct n'était présent dans
le monolithe fourni : ce déplacement de l'amélioration vers un autre prestataire
est une extension documentée, sans retrait de l'amélioration au casino.
