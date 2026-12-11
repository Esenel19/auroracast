# Étape 17 (TP7) : matrice horizons × modèles, seuils par horizon, test final intact

**Date** : 11/12/2026. **Travail en local** : scikit-learn 1.9.1, même CSV que les étapes 9 à 16
(SHA-256 `9cdbdb3b…daf6c8`). Aucune ressource cloud ; la production n'est **pas** modifiée.

Cette étape corrige le **problème B** (§ 24) : en novembre, la forêt avait été refusée à 6 h **parce
qu'elle perdait sur le test 2024+**. Le test avait donc servi à décider. Ici, le protocole sépare
physiquement les deux temps :

| Temps | Fichier | Ce qu'il lit | Preuve |
| --- | --- | --- | --- |
| 1. Décider | [`matrice.py`](matrice.py) → `matrice.json`, `decision.json` | données **avant 2024 − H** seulement | test `test_matrix_never_sees_test_rows` |
| 2. Figer | commit **46c0f33** (11/12, 12:00) | — | `decision.json` committé avant toute lecture du test |
| 3. Mesurer | [`test_final.py`](test_final.py) → `test_final.json` | le test 2024+, **une fois** | refuse si la décision n'est pas committée, a été retouchée, ou diffère d'une lecture précédente |

Avant le commit, `test_final.py` a bien refusé de tourner
([`sortie_refus_avant_commit.txt`](sortie_refus_avant_commit.txt), code 1). Les 3 refus sont
couverts par `tests/test_tp7_decision.py` (5 tests).

---

## 1. Validation glissante et règle de décision

**Validation glissante, fenêtre croissante.** Pour chaque année Y de **2018 à 2023**, chaque modèle
est appris sur tout ce qui précède Y (zone d'exclusion de H heures, préparation refaite), puis il
prédit l'année Y. Six années couvrent le minimum (2018-2020) et la montée (2021-2023) du cycle
solaire. La dernière s'arrête à 2024 − H, pour que sa cible ne déborde pas sur le test.

> Au passage, `src/auroracast/model/tune.py` (3 années, 2021 à 2023) ne retire pas ces H dernières
> heures de 2023 : quelques cibles de sa validation portaient sur début 2024. L'effet est minime,
> mais c'est une seconde fuite vers le test, à corriger si `tune.py` est réutilisé.

**Règle écrite avant de voir les résultats** (docstring de `matrice.py`, recopiée dans `decision.json`) :
1. éligibles : V1, V2-A, V2-C, V2-D. V2-B est écarté à l'étape 16, car ses probabilités sont
   volontairement décalées ;
2. critère : **PR AUC moyenne des 6 années**, chaque année comptant autant ;
3. à moins de 0,005 du meilleur, on prend le plus petit **Brier**, puis le modèle le plus simple ;
4. seuil d'alerte : celui qui maximise le **F1** sur les 6 années réunies du modèle retenu.

## 2. La matrice (validation glissante 2018-2023)

PR AUC moyenne des 6 années (± écart type), puis métriques sur les 6 années réunies. Le détail par
année est dans `matrice.json` ; graphiques : [`matrice_pr_auc_6h.png`](graphiques/matrice_pr_auc_6h.png),
[`24h`](graphiques/matrice_pr_auc_24h.png), [`48h`](graphiques/matrice_pr_auc_48h.png).

| Horizon | Modèle | PR AUC moy. | Années gagnées / 6 | Brier | ECE | Log-loss |
| --- | --- | --- | --- | --- | --- | --- |
| **6 h** | V1 logistique | 0,509 ± 0,083 | 1 | 0,0464 | 0,006 | 0,165 |
| | V2-A sans f107 | 0,510 ± 0,083 | 0 | 0,0464 | 0,006 | 0,165 |
| | V2-B pondéré (écarté) | 0,493 | — | 0,1051 | 0,177 | 0,346 |
| | **V2-C forêt** | 0,515 ± 0,086 | 2 | **0,0457** | **0,003** | **0,162** |
| | V2-D boosting | **0,517** ± 0,085 | **3** | 0,0463 | 0,009 | 0,165 |
| | réf. fréquence historique | 0,072 | — | 0,0674 | 0,012 | 0,262 |
| | réf. fréquence sachant le Kp | 0,383 | — | 0,0495 | 0,008 | 0,180 |
| **24 h** | V1 logistique | 0,474 ± 0,094 | 0 | 0,1135 | 0,013 | 0,376 |
| | V2-A sans f107 | 0,474 ± 0,093 | 0 | 0,1137 | 0,014 | 0,377 |
| | V2-B pondéré (écarté) | 0,463 | — | 0,1717 | 0,222 | 0,526 |
| | **V2-C forêt** | **0,501** ± 0,090 | **6** | **0,1109** | **0,009** | **0,365** |
| | V2-D boosting | 0,456 ± 0,107 | 0 | 0,1163 | 0,028 | 0,389 |
| | réf. fréquence historique | 0,174 | — | 0,1447 | 0,013 | 0,466 |
| | réf. fréquence sachant le Kp | 0,389 | — | 0,1193 | 0,008 | 0,393 |
| **48 h** | V1 logistique | 0,478 ± 0,107 | 0 | 0,1724 | 0,017 | 0,526 |
| | V2-A sans f107 | 0,477 ± 0,105 | 0 | 0,1742 | 0,021 | 0,531 |
| | V2-B pondéré (écarté) | 0,472 | — | 0,2101 | 0,189 | 0,611 |
| | **V2-C forêt** | **0,513** ± 0,106 | **6** | **0,1668** | 0,021 | **0,510** |
| | V2-D boosting | 0,464 ± 0,122 | 0 | 0,1776 | 0,044 | 0,545 |
| | réf. fréquence historique | 0,274 | — | 0,2009 | 0,058 | 0,592 |
| | réf. fréquence sachant le Kp | 0,421 | — | 0,1780 | 0,014 | 0,540 |

**Lecture**
- À **24 et 48 h**, la forêt gagne **les 6 années sur 6** : le choix ne dépend pas de la phase du
  cycle solaire.
- À **6 h**, forêt et boosting sont ex aequo (écart 0,003 < 0,005). La règle tranche par le Brier :
  c'est la **forêt**, qui a aussi la meilleure calibration (ECE 0,003). La logistique reste à 0,008
  derrière. L'écart est faible, mais la règle a été fixée à l'avance.
- L'écart type entre années (≈ 0,09) est **dix fois** plus grand que les écarts entre modèles : la
  difficulté de l'année (2020, minimum solaire, est la plus dure) pèse plus que l'algorithme. C'est
  pour cela que la décision porte sur 6 années, et pas sur 2022-2023 seules.
- **V2-A** (sans `f107`) = V1 en PR AUC, mais toujours un peu moins bien calibré : on garde `f107`,
  comme à l'étape 16.

## 3. Décision figée et seuils par horizon

| Horizon | Modèle retenu | Seuil (F1 max, 2018-2023 réunies) | Précision | Rappel | F1 | Seuils par année (pour info) |
| --- | --- | --- | --- | --- | --- | --- |
| 6 h | **V2-C forêt** | **0,31** | 0,54 | 0,50 | 0,518 | 0,16 à 0,35 |
| 24 h | **V2-C forêt** | **0,26** | 0,47 | 0,57 | 0,515 | 0,15 à 0,35 |
| 48 h | **V2-C forêt** | **0,30** | 0,49 | 0,57 | 0,525 | 0,17 à 0,33 |

Les seuils « idéaux » d'une année isolée varient du simple au double (0,15 à 0,35) : un seuil réglé
sur 2022-2023 seules, comme le 0,24 de V1, est fragile. Le seuil réglé sur 6 années est plus stable.

## 4. Lecture unique du test final (2024-01-01 → 2026-12-07)

Modèle retenu appris sur tout ce qui précède 2024 − H, avec le **seuil figé**, jamais réglé sur le test
([`sortie_test_final.txt`](sortie_test_final.txt), `test_final.json`, décision SHA vérifiée).

| Horizon | n | Positifs | PR AUC forêt | Réf. fréquence sachant le Kp | Brier | ECE | Précision | Rappel | F1 au seuil figé |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 h | 8 544 | 15,8 % | **0,721** | 0,580 | 0,0771 | 0,018 | 0,61 | 0,66 | **0,638** |
| 24 h | 8 533 | 31,9 % | **0,723** | 0,604 | 0,1516 | 0,029 | 0,56 | 0,76 | **0,648** |
| 48 h | 8 517 | 45,8 % | **0,743** | 0,648 | 0,2027 | 0,050 | 0,57 | 0,82 | **0,671** |

Par année du test (forêt) :

| Horizon | 2024 : positifs / PR AUC / ECE | 2025 | 2026 (jusqu'au 07/12) |
| --- | --- | --- | --- |
| 6 h | 11 % / 0,695 / 0,026 | 23 % / 0,766 / 0,032 | 13 % / 0,656 / 0,012 |
| 24 h | 24 % / 0,621 / 0,041 | 43 % / 0,802 / 0,059 | 29 % / 0,680 / 0,036 |
| 48 h | 36 % / 0,633 / 0,039 | **58 %** / 0,837 / **0,117** | 43 % / 0,691 / 0,062 |

**Ce que le test confirme**
- La forêt **bat la meilleure référence aux 3 horizons** sur le test entier.
- **La calibration tient à 6 et 24 h** (ECE ≤ 0,03 sur le test entier).
- **La dérive de l'étape 16 se retrouve** : en 2025, au maximum du cycle, la forêt à 48 h annonce
  46 % pour 58 % observés (ECE 0,117). C'est exactement le cas qu'un calibrateur figé ne corrige pas.
  L'alerte de dérive de l'étape 18 est donc nécessaire.

**Ce qu'il ne faut pas en conclure**
- **La PR AUC du test (0,72) n'est pas « meilleure » que celle de la validation (0,50).** La PR AUC
  dépend du taux de positifs, qui est 2 fois plus élevé en 2024-2026 (maximum solaire). La bonne
  comparaison est **l'écart à la référence** de la même période : +0,14 sur le test à 6 h, contre
  +0,13 en validation glissante. C'est du même ordre, donc il n'y a pas de sur-apprentissage visible.
- **Ce test n'est pas vierge** : il avait déjà été regardé en novembre (problème B). Le protocole
  garantit qu'il n'a servi à **aucune décision de cette étape**, mais pas qu'il n'a jamais été vu. Le
  seul test réellement intact est désormais **prospectif** : les données postérieures au
  08/12/2026 (extraction du CSV), à noter sur la même décision figée dans quelques mois.

## 5. Conséquences pour la production (rien n'est changé ici)

| Horizon | Production actuelle (`config.json`) | Décision de l'étape 17 | Écart |
| --- | --- | --- | --- |
| 6 h | régression logistique | **forêt** (réglages 24 h : feuilles ≥ 25) | **à changer** |
| 24 h | forêt, feuilles ≥ 25 | forêt, mêmes réglages | aucun |
| 48 h | forêt, feuilles ≥ 100 | forêt, mêmes réglages | aucun |

En production, le seuil d'alerte est recalculé à chaque entraînement sur la validation 2022-2023 seule (`train.py`, ligne 241) : il faudrait le remplacer par les seuils figés 0,31 / 0,26 / 0,30, issus des 6 années. Mettre la forêt à 6 h en
production modifie `config.json` puis passe par la CI et l'entraînement planifié : c'est une
décision à valider avant de la faire.

## 6. Limites

- Les données d'apprentissage utilisent le Kp définitif et OMNI (problème C) : en temps réel, les
  performances peuvent être inférieures.
- V1 et V2-A passent par la logistique de scikit-learn (même objectif que `train_v1.py`).
- Une seule graine pour la forêt (42) ; l'écart forêt / boosting à 6 h (0,003) est sous le bruit
  attendu d'une graine à l'autre, ce que la règle d'ex aequo prévoyait.
- Le seuil maximise le F1, qui donne autant de poids aux fausses alertes qu'aux événements manqués.
  Un autre coût (par exemple « ne rien manquer » pour un observateur prêt à sortir) donnerait un
  autre seuil, à partir des mêmes probabilités.

## 7. Courbes précision-rappel (ajout du 11/12, sans nouvelle décision)

[`courbes_pr.py`](courbes_pr.py) relit le test avec la **décision figée**. Il vérifie le même garde-fou
que `test_final.py` (décision committée et inchangée), et contrôle que l'aire sous chaque courbe redonne
la PR AUC publiée au § 4 (0,721 / 0,723 / 0,743 : identiques). Rien n'est réglé à partir de ces courbes.
Graphiques : [`courbe_pr_6h.png`](graphiques/courbe_pr_6h.png), [`24h`](graphiques/courbe_pr_24h.png),
[`48h`](graphiques/courbe_pr_48h.png).

Chaque point de la courbe correspond à un seuil d'alerte : rappel = part des événements Kp ≥ 4
signalés, précision = part des alertes justes. La ligne pointillée est le **hasard** : sa précision
est égale au taux de positifs, quel que soit le rappel.

| Horizon | Seuil 0,10 : rappel / précision / alertes | **Seuil figé** | Seuil 0,50 |
| --- | --- | --- | --- |
| 6 h | 0,91 / 0,37 / 3 333 | **0,31 : 0,66 / 0,61 / 1 465** | 0,47 / 0,79 / 813 |
| 24 h | 0,97 / 0,37 / 7 128 | **0,26 : 0,76 / 0,56 / 3 695** | 0,47 / 0,76 / 1 703 |
| 48 h | 1,00 / 0,46 / 8 504 | **0,30 : 0,82 / 0,57 / 5 658** | 0,46 / 0,76 / 2 342 |

**Lecture**
- La forêt est **au-dessus de la référence « fréquence sachant le Kp » sur presque toute la courbe**,
  pas seulement en moyenne. La référence est en escalier, car elle ne donne que 10 probabilités
  possibles (une par valeur entière du Kp).
- **Le seuil figé se place dans le « coude »** : à 24 h, passer de 0,26 à 0,50 ferait gagner 20 points
  de précision, mais perdre 29 points de rappel (une nuit d'activité sur deux manquée). Descendre à
  0,10 doublerait le nombre d'alertes pour 21 points de rappel en plus.
- **Le choix du F1 favorise le rappel**, ce qui convient à l'usage : manquer une nuit d'activité coûte
  plus cher qu'une sortie pour rien. Un autre usage (alerte rare, très fiable) prendrait un point plus
  à gauche **de la même courbe**, sans changer de modèle.
