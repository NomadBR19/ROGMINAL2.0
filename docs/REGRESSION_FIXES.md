# Corrections isolées pendant la migration

Le monolithe `rpg_roguelike_terminal.py` reste intact comme référence. Les
corrections ci-dessous sont appliquées à son AST par `RuleCorrections` dans
`tools/extract_core.py` avant l'extraction des points de décision. Régénérer
`rules.py` conserve donc ces quatre corrections ; aucune modification manuelle
du fichier généré n'est nécessaire.

| Cas | Comportement initial | Correction |
| --- | --- | --- |
| Bonus d'or `greed` | Le combat créditait l'or avant le multiplicateur, puis annonçait la somme augmentée. | Le crédit a lieu après application de `greed` ; le montant reçu correspond au montant annoncé. Le multiplicateur et les autres récompenses restent les mêmes. |
| Piège mortel | Une blessure de déplacement pouvait laisser le joueur à 0 PV tout en continuant les rencontres, ramassages et déplacements suivants. | Après résolution du dialogue d'événement, la boucle rend immédiatement `dead` si le joueur n'est plus vivant. Aucun butin ni déplacement supplémentaire n'est traité. |
| Effets booléens d'un objet amélioré | En Python, `bool` est un sous-type de `int` : l'amélioration transformait `True` en `2`, et pouvait transformer `False` en `1`. | La branche numérique entière exclut explicitement les booléens. Les drapeaux restent strictement `True` ou `False`, les vrais nombres gardent leur progression native. |
| Fragments ajoutés en lot | La normalisation du sac remplaçait sa liste au cours d'une conversion. Les unités suivantes du même lot pouvaient être ajoutées dans une ancienne liste et disparaître. | Chaque insertion retrouve la liste active. Un lot et des insertions unitaires équivalentes donnent les mêmes fragments restants et les mêmes bonus permanents. Les capacités du sac et la conversion par cinq sont conservées. |

`tests/test_regression_fixes.py` contient sept tests comportementaux : paiement
et annonce du bonus d'or, événement mortel avant ramassage, événement non
mortel, amélioration des effets booléens et numériques, lots de fragments de
plusieurs tailles, réemploi d'une place libérée et refus d'un sac plein.

```powershell
python tools/extract_core.py
python -m unittest discover -s tests -p test_regression_fixes.py -v
```

Les suites `test_core_extraction.py` et `test_rules.py` vérifient séparément la
parité des mécaniques non concernées avec le monolithe original. Le test de
parité des récompenses de combat utilise un personnage sans `greed` ; le cas
avec `greed` possède volontairement un résultat corrigé.

Depuis le 30 septembre, les deux tests de pièges utilisent une case de piège
réelle, conformément à A1. Le piège mortel termine la partie avant les rencontres,
le butin et un second pas ; le piège non mortel rend directement l'exploration.
La transformation `RoomEvents` conserve cette protection dans le code régénéré.
Les événements aléatoires ne déclenchent plus de piège, de source ou de bourse.
