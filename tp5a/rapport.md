# TP5A AuroraCast : fonctions de coût et dérivées (étape 14)

**Date** : 11/12/2026. **Travail en local** (Python 3.12, aucun service cloud, aucune ressource).
Dossier : `tp5a/`, séparé des TP4A et TP4B, qui ne sont pas modifiés.
**Script** : [`analyse_cout.py`](analyse_cout.py) vérifie chaque calcul à 1e-6 près. **Résultats bruts** :
[`resultats.json`](resultats.json). **Tests** : `tests/test_tp5a.py` (8 tests, sortie dans
[`sortie_tests.txt`](sortie_tests.txt)).

Aucun nouveau modèle n'est entraîné : le § 02 relit le modèle V1 enregistré à l'étape 10.

---

## 02 — Reprendre le modèle V1

| Élément | Constat et preuve |
| --- | --- |
| **Cible / unité** | `aurora_kp4_24h` : 1 si le Kp atteint 4 au moins une fois dans les 24 h après l'émission, sinon 0 (classe binaire, sans unité). C'est un **potentiel** d'activité géomagnétique, pas une aurore observée. Le modèle produit une **probabilité** de la classe 1. |
| **Fonction optimisée / ligne du code** | `tp4a/train_v1.py`, fonction `train_gd` (lignes 173 à 201). Coût écrit ligne 196 : `log_loss(y, p) + l2 / 2 * sum(v * v for v in w[1:])`, soit **J(w) = −1/n Σ [y ln p + (1−y) ln(1−p)] + 0,001/2 × Σ_{j≥1} w_j²**. Gradient lignes 184 à 188 : `err = p − y`, puis `+ l2 × w_j`, sans pénaliser la constante w0. |
| **Métrique / baseline / période** | Métriques : PR AUC (événements rares), Brier, log-loss, F1 au seuil choisi sur la validation. Baselines : fréquence historique, climatologie mensuelle, persistance du Kp. Validation **2022-01-01 → 2023-12-30, n = 5 832**, 28,0 % de positifs. Le test 2024 → n'est pas utilisé. |
| **Coefficients / transformations** | 12 variables plus une constante. Manquantes remplacées par la **médiane de l'apprentissage**, puis **centrage-réduction** avec la moyenne et l'écart type de l'apprentissage (2010-2021, n = 35 056). L2 = 0,001, hors constante. Les poids sont dans `tp4a/preuves/cloudshell/model.json`. |

**Le coût n'est pas la métrique affichée** : V1 minimise l'entropie croisée pénalisée, mais elle
est jugée sur la PR AUC et le Brier. Aucune de ces deux métriques n'est dérivable de façon simple
(la PR AUC dépend d'un classement) : on optimise un substitut dérivable, puis on mesure ce qui
compte pour la décision.

---

## 03 — Mesurer une erreur de prévision (exercices communs, données ORION pédagogiques)

Ces données servent à l'exercice : ce ne sont pas des données métier d'AuroraCast.

**Étape 1 — Erreurs** (e = p − y ; un signe négatif signifie une sous-estimation)

| Obs. | Réel y | Prévu p | e = p − y | \|e\| | e² |
| --- | --- | --- | --- | --- | --- |
| 1 | 20 | 18 | −2 | 2 | 4 |
| 2 | 25 | 30 | 5 | 5 | 25 |
| 3 | 30 | 27 | −3 | 3 | 9 |
| 4 | 15 | 16 | 1 | 1 | 1 |
| 5 | 40 | 28 | −12 | 12 | 144 |
| **Somme** | | | **−11** | **23** | **183** |

**Étape 2 — Métriques**
- MAE = 23 / 5 = **4,600** articles
- MSE = 183 / 5 = **36,600** articles²
- RMSE = √36,6 = **6,050** articles

**Étape 3 — Erreur extrême** (dernière prévision = 0, soit e = −40, |e| = 40, e² = 1 600)
- sommes : |e| = 2 + 5 + 3 + 1 + 40 = 51 ; e² = 4 + 25 + 9 + 1 + 1 600 = 1 639
- MAE = 51 / 5 = **10,200** ; MSE = 1 639 / 5 = **327,800** ; RMSE = √327,8 = **18,105**

| Métrique | Avant | Après | Variation absolue | Variation relative |
| --- | --- | --- | --- | --- |
| MAE | 4,600 | 10,200 | +5,600 | **+121,7 %** |
| MSE | 36,600 | 327,800 | +291,200 | **+795,6 %** |
| RMSE | 6,050 | 18,105 | +12,055 | **+199,3 %** |

**Q1.** La **MSE** réagit le plus (+796 %) : elle élève chaque erreur **au carré**. L'erreur de 40
pèse 1 600, soit 98 % de la somme. La RMSE, racine de la MSE, atténue cet effet (+199 %), et la MAE,
linéaire, encore plus (+122 %).

**Q2.** La **MAE** et la **RMSE** s'expriment en articles. La MSE s'exprime en articles², ce qui la
rend difficile à interpréter directement.

**Q3.** Parce que des erreurs **positives et négatives se compensent** : +10 et −10 donnent une
moyenne signée nulle, alors que chaque prévision est fausse de 10. La moyenne signée mesure le
**biais**, pas l'ampleur des erreurs. Ici, elle vaut −2,2 : le modèle sous-estime en moyenne.

**Q4.** Une sous-estimation de 40 articles conduit à une **rupture de stock** : ventes perdues,
clients mécontents, commande urgente plus chère. L'équivalent pour AuroraCast est l'**épisode de
Kp ≥ 4 manqué** (faux négatif) : l'utilisateur n'est pas prévenu d'un potentiel d'activité.

---

## 04 — Coût et robustesse : Huber

**Étape 4 — Huber, δ = 2** : H(e) = e²/2 si |e| ≤ 2 ; sinon H(e) = 2 × (|e| − 1).

| Erreur | \|e\| | Branche | Huber | e²/2 |
| --- | --- | --- | --- | --- |
| −2 | 2 | quadratique (\|e\| ≤ 2) | 4/2 = **2,0** | 2,0 |
| 5 | 5 | linéaire | 2 × (5 − 1) = **8,0** | 12,5 |
| −3 | 3 | linéaire | 2 × (3 − 1) = **4,0** | 4,5 |
| 1 | 1 | quadratique | 1/2 = **0,5** | 0,5 |
| −12 | 12 | linéaire | 2 × (12 − 1) = **22,0** | 72,0 |
| **Moyenne** | | | 36,5 / 5 = **7,300** | 91,5 / 5 = **18,300** (= MSE/2) |

Avec la prévision extrême (e = −40) : Huber = 2 × (40 − 1) = 78, d'où une moyenne de
(2 + 8 + 4 + 0,5 + 78) / 5 = **18,500** ; demi-MSE = 1 600/2 = 800, d'où une moyenne de **163,900**.

| δ (formule générale δ × (\|e\| − δ/2)) | Huber avant | Huber après | Variation |
| --- | --- | --- | --- |
| 1 | 4,100 | 9,700 | +137 % |
| 2 | 7,300 | 18,500 | +153 % |
| 5 | 13,400 | 41,400 | +209 % |
| demi-MSE (δ infini) | 18,300 | 163,900 | **+796 %** |

Plus δ est grand, plus Huber ressemble à la MSE. Plus δ est petit, plus elle ressemble à la MAE.

**Q5.** La dérivée de Huber vaut **e** dans la zone quadratique, mais **±δ** au-delà : elle est
**plafonnée**. Une erreur de 40 ne pousse pas les coefficients 20 fois plus fort qu'une erreur de 2,
comme avec la MSE (dérivée 2e) ; elle pousse avec la même force maximale δ. Une valeur extrême ne
peut donc pas, à elle seule, tirer tout le modèle vers elle.

**Q6.** **Non.** Une vente exceptionnelle (promotion, événement local) peut être **vraie**. La
supprimer ou la corriger ferait apprendre au modèle un monde sans pics. Huber permet de la **garder**
en limitant son influence, plutôt que de l'effacer.

**Q7. Dans AuroraCast**, un Kp de 8 ou 9 est rare, mais **réel** : il y a eu Kp 9 en mai 2024 et
Kp 8 le 23-24/04/2023. Pour distinguer une anomalie d'un événement réel :
- **bornes physiques** : Kp dans [0, 9] (contrôle technique) ;
- **cohérence interne** : R1 (Kp ≤ maximum sur 24 h) et R4 (cibles recalculées depuis le Kp), de
  l'étape 13 ;
- **cohérence physique entre sources** : une vraie tempête s'accompagne d'un vent solaire rapide et
  d'un Bz fortement négatif ; un Kp de 9 avec un vent calme est suspect ;
- **persistance** : une tempête dure plusieurs tranches de 3 h, alors qu'une faute de saisie est
  isolée ;
- **deuxième source** : comparer le Kp GFZ et le Kp NOAA.

On voit d'ailleurs le cas réel dans V1 (§ 08) : la tranche la plus coûteuse de la validation est le
24/04/2023 à 09:00, en fin de tempête G4. C'est une vraie donnée, pas une erreur.

---

## 05 — De la pente à la dérivée

**Étape 5 — Pentes de f(x) = x² depuis A = (2, 4)**

| x | B = (x, x²) | Pente (x² − 4)/(x − 2) |
| --- | --- | --- |
| 3 | (3 ; 9) | 5/1 = **5** |
| 2,5 | (2,5 ; 6,25) | 2,25/0,5 = **4,5** |
| 2,1 | (2,1 ; 4,41) | 0,41/0,1 = **4,1** |
| 2,01 | (2,01 ; 4,0401) | 0,0401/0,01 = **4,01** |

Quand x se rapproche de 2, la pente se rapproche de **4**. En effet, (x² − 4)/(x − 2) = x + 2, qui
tend vers 4 : c'est la dérivée f′(2) = 2 × 2.

**Étape 6 — Règles de dérivation** (vérifiées par différences finies dans le script)

| Expression | Étapes | Dérivée | En w = 2 |
| --- | --- | --- | --- |
| f(w) = 7 | constante | f′(w) = 0 | **0** |
| f(w) = 3w² + 4w + 2 | 3 × 2w + 4 × 1 + 0 | f′(w) = 6w + 4 | **16** |
| f(w) = w³ − 2w² + 5 | 3w² − 2 × 2w + 0 | f′(w) = 3w² − 4w | **4** |
| J(w) = (2w − 6)² | u = 2w − 6, u′ = 2 ; (u²)′ = 2u × u′ | J′(w) = 2(2w − 6) × 2 = 8w − 24 | **−8** |

**Étape 7 — Coût d'un modèle** (x = [1, 2, 3], y = [3, 6, 9], p = w × x)
- erreurs : w − 3 ; 2w − 6 = 2(w − 3) ; 3w − 9 = 3(w − 3)
- carrés : (w − 3)² ; 4(w − 3)² ; 9(w − 3)², de somme 14(w − 3)²
- **J(w) = 14(w − 3)² / 3** ; dérivée par la règle de la chaîne : **J′(w) = 28(w − 3) / 3**

| w | J(w) | J′(w) | Direction de diminution |
| --- | --- | --- | --- |
| 1 | 14 × 4 / 3 = **18,667** | 28 × (−2)/3 = **−18,667** | augmenter w |
| 3 | **0** | **0** | minimum atteint |
| 5 | **18,667** | **+18,667** | diminuer w |

**Q8.** La dérivée est la pente locale. Si elle est **négative**, J **diminue quand w augmente** : pour
descendre, il faut donc augmenter w. C'est pour cela que la descente de gradient fait
**w ← w − η × J′(w)** : moins un nombre négatif, cela fait augmenter w.

**Q9.** **Non, pas toujours.** Une dérivée nulle indique un point plat : minimum, maximum ou point
d'inflexion (comme w³ en 0). Ici, c'est bien un minimum, car J(w) = 14/3 (w − 3)² est une parabole
tournée vers le haut (J″ = 28/3 > 0) et ne prend jamais de valeur négative : J(3) = 0 est le minimum
global. C'est aussi le cas de V1 : l'entropie croisée de la régression logistique est **convexe**,
et la pénalité L2 la rend strictement convexe. Il n'y a donc qu'un minimum, et la descente de
gradient le trouve.

---

## 06 — Dérivées partielles et régularisation

**Étape 8 — Une observation** (x = 2, y = 7, w = 1, b = 1)
- p = 1 × 2 + 1 = **3** ; e = 3 − 7 = **−4** ; J = 16
- ∂J/∂w = 2e × x = 2 × (−4) × 2 = **−16** ; ∂J/∂b = 2e = **−8**
- gradient : **(−16 ; −8)**. Les deux sont négatifs : il faut augmenter w et b.

**Trois observations** (w = 1, b = 1)

| x | y | p = x + 1 | e | e² | e × x |
| --- | --- | --- | --- | --- | --- |
| 1 | 3 | 2 | −1 | 1 | −1 |
| 2 | 6 | 3 | −3 | 9 | −6 |
| 3 | 9 | 4 | −5 | 25 | −15 |
| **Somme** | | | **−9** | **35** | **−22** |

- J = 35/3 = 11,667
- ∂J/∂w = (2/3) × (−22) = **−14,667** ; ∂J/∂b = (2/3) × (−9) = **−6,000**

**Étape 9 — Pénalités** (w = [2 ; −3 ; 4], b = 5 non pénalisé, MSE = 5)
- Σ|w| = 2 + 3 + 4 = 9 ; Σw² = 4 + 9 + 16 = 29

| λ | L1 = λ × 9 | L2 = λ × 29 | Coût L1 | Coût L2 | Gradient L2 : 2λw | Gradient L1 : λ × signe(w) |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0 | 0 | 5 | 5 | [0 ; 0 ; 0] | [0 ; 0 ; 0] |
| 0,2 | **1,8** | **5,8** | **6,8** | **10,8** | [0,8 ; −1,2 ; 1,6] | [0,2 ; −0,2 ; 0,2] |
| 0,5 | 4,5 | 14,5 | 9,5 | 19,5 | [2 ; −3 ; 4] | [0,5 ; −0,5 ; 0,5] |

**Effet de λ** : plus λ est grand, plus le coût pénalise les grands coefficients, et plus l'optimum
les rapproche de 0. On obtient un modèle plus simple, moins sensible au bruit, mais qui peut perdre
du signal. Avec λ = 0, il n'y a aucune régularisation.
- **L2** pousse chaque coefficient **proportionnellement à sa taille** (2λw) : les grands
  coefficients rétrécissent vite, et aucun ne devient exactement nul.
- **L1** pousse **avec la même force λ**, quel que soit le coefficient : les petits coefficients
  finissent à **0** exactement (sélection de variables).
- |w| **n'est pas dérivable en 0** : la pente vaut −1 à gauche et +1 à droite. En 0, il y a un angle,
  pas de tangente unique. On utilise alors un **sous-gradient** (toute valeur dans [−λ ; λ]) ou un
  solveur adapté (`liblinear` dans scikit-learn).

**Dans V1** : la pénalité est écrite **L2/2 × Σw²**, si bien que son gradient vaut simplement
**L2 × w** (ligne 188). C'est la même chose que λΣw² avec λ = L2/2 = 0,0005. Le facteur ½ ne sert
qu'à simplifier la dérivée. En scikit-learn, cela correspond à C = 1/(L2 × n), ce que vérifie
`tests/test_tp4a_train_v1.py` (mêmes poids que scikit-learn).

**Q10.** La pénalité additionne les w² de **toutes** les variables. Si une variable est en km/s (de
300 à 800) et une autre sans unité (de −1 à 1), leurs coefficients ne sont pas à la même échelle :
la pénalité frapperait surtout la variable aux petites valeurs (gros coefficient), pour une raison
d'**unité**, pas d'importance. Après standardisation, toutes les variables ont un écart type de 1 :
la pénalité les traite à égalité. C'est pour cela que V1 standardise avant d'entraîner.

**Q11.** Sinon, on fait entrer de l'**information de la validation ou du test** dans l'apprentissage
(fuite) : la moyenne de 2022-2023 n'était pas connue en 2021. Dans AuroraCast, la moyenne de la
vitesse du vent solaire change avec le cycle solaire : la calculer sur toute la période ferait
« connaître » l'activité future. V1 calcule médiane, moyenne et écart type sur 2010-2021 seulement
(`fit_preparation`), puis les **réutilise** tels quels sur la validation.

**Q12.** **Non.** Une pénalité trop forte **sous-ajuste** : elle écrase aussi les coefficients utiles.
λ se choisit sur une **validation** distincte, jamais sur le test. Pour V1, 0,001 est un choix par
défaut ; le comparer à d'autres valeurs fait partie des candidats du TP6.

---

## 07 — Classification : entropie croisée

**Étape 10 — Sigmoïde** p = 1/(1 + e^(−z))
- z = −2 → 1/(1 + e²) = 1/8,389 = **0,1192**
- z = 0 → 1/2 = **0,5**
- z = 2 → 1/(1 + e^(−2)) = 1/1,1353 = **0,8808**

**Perte** L = −[y ln p + (1 − y) ln(1 − p)], en logarithme naturel

| Classe y | p | Expression simplifiée | Perte |
| --- | --- | --- | --- |
| 1 | 0,9 | −ln(0,9) | **0,1054** |
| 0 | 0,2 | −ln(1 − 0,2) = −ln(0,8) | **0,2231** |
| 1 | 0,7 | −ln(0,7) | **0,3567** |
| 0 | 0,8 | −ln(1 − 0,8) = −ln(0,2) | **1,6094** |
| **Moyenne** | | 2,2946 / 4 | **0,5737** |

Avec 0,99 en dernière ligne : −ln(0,01) = **4,6052**, d'où une moyenne de **1,3226**, soit 2,3 fois plus.
La 4ᵉ prédiction était déjà fausse : à 0,5, la classe prédite est 1 dans les deux cas. Mais à 0,99,
le modèle s'est trompé **avec certitude**. Quand p tend vers 1 alors que y = 0, −ln(1 − p) tend vers
l'**infini** : la log-loss punit sans limite la confiance mal placée. C'est ce qui la rend utile pour
juger des **probabilités**, et pas seulement des classes.

**Q13.** **Oui.** Ici, les deux versions ont la **même accuracy** au seuil de 0,5 (3 sur 4, soit 75 %),
mais une log-loss de 0,574 contre 1,323. Sur AuroraCast, V1 obtient 77,5 % d'accuracy à 0,5 et une
log-loss de 0,509 sur la validation ; un modèle qui dirait toujours « non » aurait déjà 72 %
d'accuracy, mais serait inutile. L'accuracy ne regarde que le côté du seuil où tombe p, alors que la
log-loss regarde **à quelle distance** de la vérité se trouve la probabilité.

**Q14.** ln(0) = −∞ : une seule prédiction à p = 0 pour un vrai 1 rendrait la moyenne **infinie**
(ou NaN), et le gradient inutilisable. On borne donc p dans [ε ; 1 − ε]. `analyse_cout.py` utilise
ε = 1e-15, explicite et testé ; `train_v1.py` utilise 1e-12. La sigmoïde de V1 ne renvoie jamais
exactement 0 ou 1 en théorie, mais un arrondi machine le peut.

**Q15.** La **probabilité** (par exemple 0,62) dit **à quel point** un épisode de Kp ≥ 4 est
probable. La **classe** (1 si p ≥ 0,5) est une **décision** qui jette cette nuance : 0,51 et 0,99
donnent la même alerte. Le seuil de 0,5 n'a rien de naturel : V1 choisit **0,24** sur la validation
(F1 maximal), parce que les épisodes sont minoritaires (28 %). L'étape 13 a montré que passer ce seuil
à 0,5 fait tomber le rappel de 66 % à 33 %. AuroraCast affiche la probabilité **et** la décision.

**Approfondissement multiclasse** — probabilités [0,1 ; 0,7 ; 0,2], de somme 1,0
- classe réelle 3 : −ln(0,2) = **1,6094**
- classe réelle 2 : −ln(0,7) = **0,3567**

Seule compte la probabilité donnée à la **bonne** classe : les autres n'interviennent que parce
qu'elles se partagent le reste (somme = 1). Le cas binaire est le cas particulier à deux classes
(p et 1 − p).

---

## 08 — Vérification Python et application au projet

**Script** : `analyse_cout.py` reprend le squelette de l'énoncé :
- contrôle de taille (pas de troncature silencieuse par `zip`) et `isfinite` ;
- MAE, MSE, RMSE, Huber avec δ paramétrable ;
- log-loss bornée par un ε explicite ;
- différences finies pour vérifier chaque dérivée.

**Tests** (`python -m pytest tests/test_tp5a.py -v`) : **8 sur 8 réussis** :
- calculs à 1e-6 près ;
- prédictions exactes (tout vaut 0) ;
- liste vide refusée ;
- tailles différentes refusées ;
- valeur non finie refusée ;
- continuité de Huber en |e| = δ ;
- log-loss bornée (p = 0 et p = 1 donnent un résultat fini) ;
- dérivées « à la main » identiques aux différences finies.

**Application à V1** (probabilités de la classe positive, alignées par la clé métier `time_utc`)

| Mesure | Apprentissage 2010-2021 (n = 35 056) | Validation 2022-2023 (n = 5 832) |
| --- | --- | --- |
| Entropie croisée (log-loss) | 0,355048 | **0,509162** |
| Pénalité L2 (0,001/2 × Σw²) | 0,000377 | — |
| **Coût total J(w)** | **0,355425**, identique à la dernière valeur de l'historique de convergence | — |
| Norme du gradient | 0,00039 (minimum presque atteint) | — |
| Référence « fréquence historique » (log-loss) | — | 0,626583 |
| Brier | — | 0,162799 |

**Gradient vérifié** : le gradient analytique (p − y) × x + L2 × w, comparé aux différences finies
sur la constante, `kp` et `bz_mean_3h`, donne un écart d'environ **1e-12**. La formule codée dans
`train_v1.py` est donc la bonne dérivée du coût.

**Ce qui coûte le plus cher** : le 1 % des tranches les plus mal prédites porte **6,6 %** de la
log-loss de validation.
- **24/04/2023 09:00** : y = 0, alors que p = 0,996 (perte 5,59). C'est la fin de la tempête G4 du
  23-24/04 : le Kp était très haut, le modèle a extrapolé la **persistance**, mais l'activité est
  retombée sous 4. C'est un **vrai** événement, pas une erreur de donnée.
- **07-08/01/2022** et **09/02/2022** : y = 1, alors que p ≈ 0,02 (pertes 3,7 à 3,9). Ce sont des
  hausses **soudaines** d'activité après un calme : arrivée d'une perturbation que rien, dans les
  variables des 24 h passées, ne laissait prévoir.

Ces deux familles d'erreurs (fin de tempête et début soudain) sont la limite naturelle d'un modèle
qui s'appuie surtout sur la persistance. C'est cohérent avec l'étape 11 : la référence « Kp actuel »
obtient déjà une PR AUC de 0,51.

---

## Conclusion personnelle sur le coût et la métrique du projet

> **À rédiger par l'étudiante** (l'énoncé demande une conclusion personnelle). Points d'appui :
> - V1 **optimise** l'entropie croisée, et non la PR AUC ou le F1 : c'est un substitut dérivable et
>   convexe, avec un seul minimum, que la descente de gradient atteint (gradient ≈ 0,0004, vérifié).
> - L'entropie croisée est le bon choix pour un projet **probabiliste** : elle récompense des
>   probabilités justes, et pas seulement le bon côté du seuil (Q13). C'est la base de la
>   calibration (TP6).
> - Les **métriques** de décision (PR AUC, Brier, F1 au seuil) restent nécessaires : la log-loss ne
>   dit ni quel seuil choisir, ni ce que coûte un épisode manqué.
> - Les plus grosses pertes viennent d'événements **réels** (fin de tempête, début soudain) : il ne
>   faut pas les retirer comme des anomalies (Q6, Q7). C'est la piste des variables de vent solaire
>   en temps réel.
> - Une perte « robuste » comme Huber n'a pas d'équivalent direct ici : la log-loss est déjà bornée
>   par ε, et pondérer les classes rares est une autre piste (TP6).

## Limites

- Les exercices 03 à 07 utilisent les données pédagogiques ORION, pas des données d'AuroraCast.
- L'application ne porte que sur l'horizon de 24 h et sur la validation ; le test 2024 → n'est pas
  regardé.
- La vérification du gradient porte sur 3 des 13 coordonnées, au point final seulement.
