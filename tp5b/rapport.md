# TP5B AuroraCast : programmer une descente de gradient (étape 15)

**Date** : 11/12/2026. **Travail en local**, Python 3.12, bibliothèque standard pour les exercices
(matplotlib seulement pour les graphiques). Aucun service cloud, aucune ressource. V1 n'est pas
modifié. Dossier séparé : `tp5b/`.

| Fichier | Contenu |
| --- | --- |
| [`gradient_descent.py`](gradient_descent.py) | § 03 à 05 : J(w) = (w − 3)², premiers essais puis essais avec arrêt |
| [`regression.py`](regression.py) | § 06 et 07 : droite p = wx + b, différences finies, mise à jour logistique, L2 et Huber |
| [`application_v1.py`](application_v1.py) | § 08 : première itération de V1 recalculée, courbes des essais de taux de l'étape 11 |
| [`graphiques.py`](graphiques.py) → [`graphiques/`](graphiques/) | 6 graphiques (un seul axe chacun, cas divergent à part) |
| `essais/` (30 mises à jour) et `essais_arret/` (arrêt, 1 000 au maximum) | les CSV, un par taux, **les deux séries conservées** |
| `regression_historique.csv`, `v1_convergence.csv`, `resultats_*.json` | traces brutes |
| `tests/test_tp5b.py` → [`sortie_tests.txt`](sortie_tests.txt) | **13 tests sur 13 réussis** |

Pour tout reproduire, depuis la racine du dépôt :
`python3 tp5b/gradient_descent.py && python3 tp5b/regression.py && python3 tp5b/application_v1.py && python3 tp5b/graphiques.py`

---

## 02 — Le cycle d'apprentissage dans V1

| Étape | Dans `tp4a/train_v1.py` |
| --- | --- |
| 1. Initialisation | `w = [0.0] * k` (ligne 179) : 12 poids et la constante à 0 |
| 2. Prédiction | `predict(w, x)` = sigmoïde(w · x) (lignes 157 à 165) |
| 3. Erreur et coût | `err = predict(w, xi) − yi` (ligne 184) ; coût = entropie croisée + L2/2 × Σw² (ligne 196) |
| 4. Gradient | `grad[j] += err × xi[j] / n` puis `+ l2 × w[j]`, sauf pour la constante (lignes 185 à 188) |
| 5. Mise à jour | `w[j] −= learning_rate × grad[j]` (lignes 190 et 191), tous les poids **en même temps** |
| 6. Répétition et arrêt | boucle `for epoch` ; arrêt si la norme du gradient est < 1e-5, sinon à la limite d'itérations ; refus si un poids devient non fini (lignes 189 à 200) |

---

## 03 — Premières itérations à la main : J(w) = (w − 3)², w₀ = 0, α = 0,1

| Itération | w courant | J(w) | J′(w) = 2(w − 3) | Déplacement −α J′(w) | w suivant |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | 9 | −6 | +0,6 | 0,6 |
| 1 | 0,6 | 5,76 | −4,8 | +0,48 | 1,08 |
| 2 | 1,08 | 3,6864 | −3,84 | +0,384 | 1,464 |
| 3 | 1,464 | 2,359296 | −3,072 | +0,3072 | 1,7712 |
| 4 | 1,7712 | 1,509949 | −2,4576 | +0,24576 | 2,01696 |

Les cinq premières lignes de `essais/lr_0.1.csv` sont identiques à ce tableau (vérifié par un test).

**Q1.** Le premier gradient est **négatif** (−6) : en w = 0, le coût diminue quand w augmente.
**Q2.** w **augmente** (0 → 0,6), puisqu'on soustrait α × (−6).
**Q3.** Le déplacement vaut −α × 2(w − 3) : il est **proportionnel à la distance au minimum**. Plus on
s'en approche, plus la pente est faible, et plus le pas est petit : 0,6, puis 0,48, puis 0,384…
(chaque pas est 0,8 fois le précédent).
**Q4.** **w = 3** : J(3) = 0, et J ne peut pas être négatif.
**Q5.** En partant de w = 5, le gradient est **positif** et w **diminue** : J = 4, J′ = 4, w → 4,6 ;
puis J = 2,56, J′ = 3,2, w → 4,28. Le minimum est atteint par la droite, de façon symétrique.

**Point théorique.** w_suivant − 3 = (w − 3) − 2α(w − 3) = **(1 − 2α)(w − 3)**. L'écart est multiplié
par (1 − 2α) à chaque pas. Il tend vers 0 si |1 − 2α| < 1, c'est-à-dire −1 < 1 − 2α < 1, soit
**0 < α < 1**.

**Q6.** **α = 0,5** : le facteur vaut 0, et l'écart s'annule dès la **première** mise à jour
(w = 0 → 3). **α = 1** : le facteur vaut −1, l'écart change de signe sans diminuer, et w **oscille
indéfiniment** entre 0 et 6 (coût toujours 9) : ni convergence, ni explosion.

---

## 04 et 05 — Essais programmés et taux d'apprentissage

`gradient_descent.py` reprend le squelette (coût, gradient et mise à jour complétés). Chaque CSV de
`essais/` contient **31 lignes de données et un en-tête** (vérifié).

| α | Facteur 1 − 2α | w final (30 pas) | Coût final | Comportement | Justification |
| --- | --- | --- | --- | --- | --- |
| 0,01 | 0,98 | 1,3635 | 2,678 | converge **lentement** | l'écart ne perd que 2 % par pas : encore 1,64 d'écart après 30 pas |
| 0,1 | 0,8 | 2,99629 | 1,4e-5 | converge sans osciller | facteur positif < 1 |
| 0,5 | 0 | **3** | **0** | converge en **un** pas | facteur nul |
| 0,9 | −0,8 | 2,99629 | 1,4e-5 | **oscille** en convergeant | facteur négatif, \|−0,8\| < 1 : w passe d'un côté à l'autre de 3 |
| 1,1 | −1,2 | −709,13 | 507 128 | **diverge** | \|−1,2\| > 1 : l'écart est multiplié par 1,2 à chaque pas, en changeant de signe |

Graphiques : [`w_selon_iteration.png`](graphiques/w_selon_iteration.png),
[`cout_selon_iteration.png`](graphiques/cout_selon_iteration.png) (échelle log), et le cas divergent
seul dans [`divergence_alpha_1_1.png`](graphiques/divergence_alpha_1_1.png).

**Q7.** **α = 0,5** : un seul pas. C'est un cas particulier : α = 1/J″ = 1/2 est exactement le pas de
Newton pour une parabole.
**Q8.** **α = 0,9** : il dépasse 3 à chaque pas (5,4 ; 1,08 ; 4,54…), mais de moins en moins.
**Q9.** **α = 1,1** diverge, de même que α = 2,0, ajouté à l'étape 4.
**Q10.** Parce qu'un coût **fini** peut être **énorme et en croissance** : avec α = 1,1, il vaut 507 128
après 30 pas, et encore « seulement » 2e159 après 1 000 pas. Il est fini, mais diverge. Il peut aussi
**stagner sans converger** : dans V1, avec un taux de 5, le coût reste à 0,4295 alors que la norme du
gradient reste à 0,25 (§ 08). La convergence se prouve par un **gradient proche de 0** et un coût qui
**se stabilise en baissant**, pas par un coût fini.
**Q11.** **Non.** La borne 0 < α < 1 vient de la courbure de cette parabole (J″ = 2). Pour V1, la
courbure dépend des **données** (nombre de variables, corrélations, standardisation). Dans V1, 0,5
convient, mais 5 oscille (étape 11), alors que 5 serait catastrophique ici (facteur −9). Le taux se
règle sur le vrai modèle, en regardant sa courbe de coût.

**Étape 4 — Arrêt** (`run_with_stop`, CSV dans `essais_arret/`, premiers essais conservés à part)

| α | Statut | Itérations | w final | Message |
| --- | --- | --- | --- | --- |
| 0,01 | CONVERGE | 773 | 2,9999995 | \|gradient\| < 1e-6 |
| 0,1 | CONVERGE | 70 | 2,9999995 | \|gradient\| < 1e-6 |
| 0,5 | CONVERGE | 1 | 3 | \|gradient\| < 1e-6 |
| 0,9 | CONVERGE | 70 | 2,9999995 | \|gradient\| < 1e-6 |
| 1,1 | **LIMITE** | 1 000 | −4,6e79 | 1 000 mises à jour sans convergence, sans débordement |
| 2,0 | **NON_FINI** | 322 | −1,3e154 | arrêt numérique : OverflowError en calculant (w − 3)² à l'itération 323 |

**Ce que le mécanisme détecte** : la convergence (gradient presque nul), un coût, un gradient ou un
coefficient **non fini**, et le **débordement** (OverflowError interceptée, jamais remplacée par 0).
Un taux nul, négatif ou NaN est refusé avant de commencer.

**Ce qu'il ne détecte pas** :
- une **divergence encore finie** : α = 1,1 finit en LIMITE, comme une convergence trop lente
  (α = 0,01 avec 100 pas). Il faudrait aussi surveiller la **tendance** du coût ;
- une **oscillation stable** (α = 1, ou V1 au taux 5) : le coût reste fini et constant ;
- une **erreur dans la formule du gradient** : un gradient faux peut aussi s'annuler. C'est le rôle
  des différences finies (§ 07) ;
- un **minimum local** ou un **plateau** : sans objet ici (fonctions convexes), mais pas en général.

---

## 06 — Modèle à deux coefficients : p = wx + b (MSE, w = b = 0, α = 0,05)

**Étape 5 — Première mise à jour, à la main**

| x | y | p | e = p − y | e² | e × x |
| --- | --- | --- | --- | --- | --- |
| 1 | 3 | 0 | −3 | 9 | −3 |
| 2 | 5 | 0 | −5 | 25 | −10 |
| 3 | 7 | 0 | −7 | 49 | −21 |
| 4 | 9 | 0 | −9 | 81 | −36 |
| **Somme** | | | **−24** | **164** | **−70** |

- MSE = 164 / 4 = **41**
- ∂J/∂w = 2 × (−70/4) = **−35** ; ∂J/∂b = 2 × (−24/4) = **−12** (tous deux calculés depuis l'état
  initial, **avant** toute mise à jour)
- w₁ = 0 − 0,05 × (−35) = **1,75** ; b₁ = 0 − 0,05 × (−12) = **0,6**
- nouvelles prédictions : 2,35 ; 4,1 ; 5,85 ; 7,6, d'où les erreurs −0,65 ; −0,9 ; −1,15 ; −1,4,
  et une MSE = (0,4225 + 0,81 + 1,3225 + 1,96) / 4 = **1,12875**

**Étape 6 — `regression.py`** : listes vérifiées (même taille, non vides, valeurs finies), mise à
jour **simultanée** de w et b, coût enregistré **avec les coefficients qui l'ont produit**, et coût
recalculé après la dernière mise à jour. La première mise à jour du programme donne exactement
41, −35, −12, puis 1,75, 0,6 et 1,12875 (vérifié par un test).

Après 1 000 mises à jour : **w = 2,0000000**, **b = 0,9999999**, MSE recalculée ≈ 1e-15. La droite
apprise est y = 2x + 1, exactement celle qui a produit les données. Graphiques :
[`regression_mse.png`](graphiques/regression_mse.png) et
[`regression_coefficients.png`](graphiques/regression_coefficients.png).

---

## 07 — Vérifier et interpréter

**Prédiction pour x = 5 : 11,0000001.** Ce n'est **pas** une preuve de généralisation :
- les données sont **synthétiques**, parfaitement alignées et **sans bruit** ;
- 5 est **en dehors** de l'intervalle appris [1 ; 4] (extrapolation) ;
- il n'y a **aucune donnée de validation** : le modèle n'est évalué que sur ce qu'il a vu.

Sur des données réelles, il faudrait une période distincte, comme la validation 2022-2023 de V1.

**Étape 7 — Différences finies** (h = 1e-5, w = 1, b = 0,5)

| Dérivée | Analytique | Différences finies | Écart | Tolérance 1e-5 |
| --- | --- | --- | --- | --- |
| ∂J/∂w | −17,5 | −17,50000000005 | 4,8e-11 | **réussi** |
| ∂J/∂b | −6,0 | −5,99999999995 | 5,0e-11 | **réussi** |

Ce contrôle prouve que **la dérivée est bien celle du coût codé**. Il ne prouve ni que le coût est
le bon, ni que les données sont justes, ni que le modèle généralise.

**Étape 8 — Tests de comportement** (`tests/test_tp5b.py`, 13 sur 13)

| Test | Comportement vérifié |
| --- | --- |
| Prédictions exactes | coût et gradient nuls : (0, 0, 0) pour w = 2, b = 1 |
| Tailles différentes | `ValueError` explicite (pas de troncature silencieuse par `zip`) |
| NaN ou infini | `ValueError` explicite (2 cas) |
| Taux nul, négatif ou NaN | refus **avant** l'entraînement, dans les deux scripts (3 cas) |
| Taux excessif (α = 1 sur la droite) | `FloatingPointError` « coefficients non finis », documentée ; α = 2 sur la parabole : NON_FINI |
| Tableau à la main, première mise à jour, différences finies, statuts d'arrêt, pas logistique | identiques aux calculs ci-dessus |

**Q12.** Parce qu'un programme qui **échoue silencieusement** est pire qu'un programme qui s'arrête.
Une liste tronquée par `zip`, un NaN qui se propage ou un taux négatif (qui ferait **monter** le
coût) produisent des coefficients faux mais plausibles. Les tests de cas invalides prouvent que
l'erreur est **détectée et nommée**. C'est la même logique que les 9 scénarios d'incident de
l'étape 13.

**Q13.** Parce que le modèle peut **apprendre par cœur** (surapprentissage), parce que l'avenir peut
**différer** du passé (dérive), et parce que la MSE mesure l'erreur sur des données **déjà vues**.
Dans AuroraCast, le coût d'apprentissage de V1 vaut 0,355, mais la log-loss de validation monte à
0,509 : l'activité solaire de 2022-2023 (cycle 25 en hausse) ne ressemble pas à la moyenne de
2010-2021.

---

## 08 — Application individuelle : V1 d'AuroraCast

V1 programme **déjà** sa descente de gradient (§ 02). Conformément à l'énoncé, ses essais existants
sont **réutilisés**, sans ré-entraînement (`application_v1.py`).

**Une itération de V1 expliquée** (apprentissage 2010-2021, n = 35 056, taux 0,5)
1. **Initialisation** : les 13 poids valent 0.
2. **Prédiction** : z = 0 pour toutes les tranches, donc p = sigmoïde(0) = **0,5**.
3. **Coût** : −ln(0,5) = ln 2 = **0,693147** (pénalité nulle).
4. **Gradient** : pour la constante, moyenne(p − y) = 0,5 − 0,1753 = **+0,3247**. Le modèle annonce
   50 % alors que seulement 17,5 % des tranches sont positives : il faut baisser la constante. Pour
   `kp`, **−0,164** : les tranches où le Kp est haut sont plus souvent positives, donc le poids du Kp
   doit **augmenter**. Pour `bz_mean_3h`, +0,061 : un Bz négatif (sud) va avec l'activité, donc le
   poids de Bz doit baisser (devenir négatif). La norme du gradient vaut 0,470.
5. **Mise à jour** : w ← 0 − 0,5 × gradient, tous les poids en même temps.
6. **Nouveau coût** : **0,599171**, exactement la valeur enregistrée par V1 à l'itération 1 de
   l'étape 11 (recalcul indépendant).

**Courbes réutilisées (étape 11, Cloud Shell)** : [`v1_cout_selon_iteration.png`](graphiques/v1_cout_selon_iteration.png)

| Taux | Coût à l'itération 1 | à 50 | à 400 | Norme du gradient finale | Lecture |
| --- | --- | --- | --- | --- | --- |
| 0,05 | 0,6823 | 0,4697 | 0,3588 | 0,021 | descend encore : **trop lent** (comme α = 0,01 ici) |
| **0,5** | 0,5992 | 0,3571 | **0,3554** | **0,0004** | **converge** : plateau atteint vers 50 itérations |
| 5 | 0,5718 | 0,4296 | 0,4295 | 0,25 | **bloqué** : coût fini et constant, mais gradient non nul, donc oscillation (Q10) |

Le taux 5 est le cas le plus instructif : il **commence mieux** (0,572 à l'itération 1), puis reste
coincé à 0,4295. Les pas sont trop grands pour descendre au fond de la vallée : la descente
rebondit d'un bord à l'autre. Un coût stable ne suffisait pas à conclure : il fallait regarder le
gradient.

**Une mise à jour de classification** (x = 2, y = 1, w = b = 0, α = 0,1)
- z = 0, p = sigmoïde(0) = 0,5 ; dw = (p − y)x = **−1** ; db = p − y = **−0,5**
- w = 0,1 ; b = 0,05 ; z = 0,25 ; p = **0,5622**
- log-loss : −ln(0,5) = **0,6931**, puis −ln(0,5622) = **0,5759** : elle baisse, car p se rapproche
  de la vraie classe.

Le gradient de la logistique a **la même forme** que celui de la MSE : (prédiction − réel) × x,
sans le facteur 2. C'est ce qui rend la ligne 184 de V1 aussi simple.

**V1 face à la bibliothèque utilisée en production** (`src/auroracast/model/train.py`) :
- **À 6 h**, `LogisticRegression` de scikit-learn optimise le **même objectif** (entropie croisée
  + L2 : C = 1/(L2 × n) donne les mêmes poids, testé dans `tests/test_tp4a_train_v1.py`). Mais son
  solveur `lbfgs` est **quasi-Newton** : il estime la courbure et choisit lui-même la longueur du
  pas. Il n'y a pas de taux d'apprentissage à régler, et la convergence demande beaucoup moins
  d'itérations.
- **À 24 et 48 h**, la production utilise une **forêt aléatoire**. Elle n'a **ni coefficients, ni
  gradient** : chaque arbre est construit par découpages successifs qui réduisent l'impureté de
  Gini, sur un échantillon tiré au hasard, et la forêt fait la **moyenne** des arbres.
- Le **gradient boosting**, que le projet n'utilise pas, se situe entre les deux : il ajoute les
  arbres **un par un**, chacun ajusté au gradient négatif de la perte (pour la log-loss, les résidus
  y − p). C'est une descente de gradient **dans l'espace des fonctions** : on ajoute un arbre, on ne
  déplace pas des coefficients.

---

## Approfondissements facultatifs (`regression.py`, mêmes données, même taux)

| Essai | w | b | Coût d'apprentissage |
| --- | --- | --- | --- |
| L2, λ = 0 | 2,000 | 1,000 | ≈ 0 |
| L2, λ = 0,1 (b non pénalisé) | **1,852** | **1,370** | 0,370 |
| Cible extrême (y₄ = 40 au lieu de 9), MSE | **11,30** | −14,50 | 72,1 |
| Cible extrême, gradient de Huber (δ = 1, α = 0,1) | **4,00** | −2,00 | 7,25 (Huber) |

- **L2** rétrécit w (2 → 1,85), et b, qui n'est pas pénalisé, compense (1 → 1,37). Le coût
  d'apprentissage **augmente** : c'est le prix de la simplicité. Il ne dit rien de la
  généralisation.
- **Huber** limite l'influence de la valeur extrême : avec la MSE, la droite est emportée
  (prédictions −3,2 ; 8,1 ; 19,4 pour 3 ; 5 ; 7) ; avec Huber, elle l'est beaucoup moins
  (2 ; 6 ; 10). Mais elle reste tirée : avec 4 points, et la valeur extrême au bout de
  l'intervalle (x = 4), Huber ne suffit pas.
- On ne conclut **pas** sur la généralisation à partir de ces coûts d'apprentissage. Pour V1, ces
  comparaisons devront se faire sur la **validation** 2022-2023, avec les mêmes tranches, la
  standardisation apprise sur 2010-2021 seulement, et jamais sur le test.

---

## Analyse personnelle

> **À rédiger par l'étudiante** (l'énoncé demande une analyse personnelle). Points d'appui :
> - Le taux d'apprentissage ne se choisit pas « dans l'absolu » : la borne 0 < α < 1 de la parabole
>   ne vaut pas pour V1, où 0,5 converge et 5 reste bloqué.
> - Un coût fini ou stable ne prouve pas la convergence (α = 1,1 et V1 au taux 5) : il faut le
>   gradient.
> - Les différences finies vérifient la dérivée, pas le reste du pipeline.
> - La production utilise `lbfgs` (même objectif, pas réglé automatiquement) et des forêts (pas de
>   gradient du tout) : savoir ce que fait chaque optimiseur évite de lui prêter des propriétés
>   qu'il n'a pas.

## Limites

- Les exercices 03 à 07 portent sur des fonctions et des données pédagogiques, sans bruit.
- Pour V1, l'historique de convergence n'a qu'un point toutes les 50 itérations ; la comparaison
  des taux est faite sur le coût d'**apprentissage**, à 24 h seulement.
- Le mécanisme d'arrêt ne détecte ni une divergence encore finie, ni une oscillation stable (voir
  l'étape 4).
