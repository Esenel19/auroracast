# Étape 16 (TP6) : candidats V1, V2-A à V2-D et calibration sur des données distinctes

**Date** : 11/12/2026. **Travail en local** : scikit-learn 1.9.1 (comme la production), même CSV que les
étapes 9 à 15 (SHA-256 `9cdbdb3b…daf6c8`). Aucune ressource cloud. `tp4a/train_v1.py` n'est pas
modifié, et la production (`src/auroracast/model/`) non plus.

Il n'existe pas d'énoncé ORION pour cette étape : le TP5B clôt le module. Elle répond au **problème D**
du retour de Jérémie (§ 23) : « la forêt aléatoire, en production à 24 et 48 h, a des probabilités
souvent mal calibrées ».

**Le test 2024+ n'est jamais chargé dans les calculs** (problème B) : `periods` refuse toute tranche
≥ 2024, ce qui est vérifié par un test. Toutes les notes ci-dessous portent sur la **validation
2022-2023**.

| Fichier | Contenu |
| --- | --- |
| [`calibration.py`](calibration.py) | Variante 1 : modèles appris sur 2010-2019, calibrateurs sur 2020-2021, notés sur 2022-2023 |
| [`calibration_croisee.py`](calibration_croisee.py) | Variante 2 : calibrateurs appris sur les prédictions hors échantillon de 2010-2021 (blocs annuels) |
| [`graphiques.py`](graphiques.py) → [`graphiques/`](graphiques/) | 9 diagrammes de fiabilité (un seul axe chacun) |
| `resultats_calibration*.json`, `sortie_calibration*.txt` | résultats bruts, dont les 10 classes de fiabilité de chaque essai |
| `tests/test_tp6_calibration.py` | 4 tests : périodes disjointes avec zone d'exclusion et sans test, ECE, calibrateurs, clés |

Pour tout reproduire : `python tp6/calibration.py && python tp6/calibration_croisee.py && python tp6/graphiques.py`
(environ 12 minutes, à cause de V1 en Python pur dans la variante 1).

---

## 1. Les candidats

| Candidat | Modèle | Pourquoi l'essayer |
| --- | --- | --- |
| **V1** | régression logistique par descente de gradient (`train_v1.py`), 12 variables | modèle de référence des étapes 9 à 15 ; même objectif que la logistique de production à 6 h |
| **V2-A** | V1 sans `f107` | étape 11 : retirer `f107` ne coûtait pas 0,001 de PR AUC |
| **V2-B** | logistique pondérée (`class_weight="balanced"`) | favorise le rappel des événements rares, mais **décale volontairement** les probabilités : sert de témoin pour la calibration |
| **V2-C** | forêt aléatoire, réglages de production (`config.json`) | le modèle visé par le problème D (24 et 48 h) |
| **V2-D** | gradient boosting d'arbres (`HistGradientBoosting`) | descente de gradient dans l'espace des fonctions (TP5B) ; réputé bien calibré |

Les mêmes 12 variables et la même préparation (médiane, centrage-réduction appris sur la période
d'ajustement seule) sont utilisées partout. Seul V2-A retire `f107`.

## 2. Ce que l'on mesure

- **Diagramme de fiabilité** : les tranches de validation sont rangées en 10 classes selon la
  probabilité annoncée (0 à 0,1, 0,1 à 0,2…). Pour chaque classe, on compare la probabilité moyenne
  annoncée à la fréquence réelle des événements Kp ≥ 4. Bien calibré veut dire sur la diagonale :
  « 30 % annoncés » doit donner un événement environ 3 fois sur 10.
- **ECE** (erreur de calibration attendue) : écart moyen à la diagonale, pondéré par la taille des
  classes. 0 = parfait.
- **Log-loss et Brier** : ils mêlent calibration et finesse ; plus bas = mieux.
- **PR AUC** : capacité à **classer** les tranches. Une calibration sigmoïde ne la change pas
  (transformation croissante). La calibration isotone peut la baisser un peu, car elle crée des
  paliers et donc des égalités.
- **Calibrateurs** : **sigmoïde** (Platt : une logistique sur logit(p), 2 paramètres) et **isotone**
  (fonction en escalier croissante, sans forme imposée, plus souple mais plus gourmande en données).

## 3. Variante 1 : calibration sur 2020-2021 (période distincte « classique »)

Modèles appris sur 2010-2019, calibrateurs appris sur 2020-2021, tout est noté sur 2022-2023 (sortie
complète : [`sortie_calibration.txt`](sortie_calibration.txt)).

| Horizon | Candidat | ECE brute | ECE sigmoïde | ECE isotone | Brier brut | Brier sigmoïde | PR AUC brute |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 h | V1 | 0,016 | 0,018 | **0,011** | 0,0752 | 0,0752 | 0,577 |
| 6 h | V2-B | **0,241** | **0,016** | 0,010 | 0,1619 | **0,0770** | 0,559 |
| 6 h | V2-C | **0,009** | 0,012 | 0,012 | 0,0734 | 0,0736 | 0,595 |
| 24 h | V1 | **0,036** | 0,056 | 0,055 | 0,1629 | 0,1653 | 0,597 |
| 24 h | V2-B | 0,230 | **0,058** | 0,053 | 0,2228 | 0,1667 | 0,589 |
| 24 h | V2-C | **0,038** | 0,064 | 0,062 | **0,1598** | 0,1628 | 0,617 |
| 48 h | V1 | **0,059** | 0,103 | 0,100 | 0,2258 | 0,2322 | 0,624 |
| 48 h | V2-C | **0,076** | 0,105 | 0,103 | **0,2191** | 0,2244 | 0,656 |

(V2-A et V2-D : voir la sortie complète ; même conclusion.)

**Résultat : à 24 et 48 h, calibrer sur 2020-2021 dégrade tous les candidats**, sauf V2-B. Exemple :
pour la forêt à 24 h, l'ECE passe de 0,038 à 0,064.

**Cause : un changement de régime solaire entre les périodes.**

| Période | Positifs à 6 h | à 24 h | à 48 h |
| --- | --- | --- | --- |
| ajustement 2010-2019 | 8,4 % | 18,7 % | 28,7 % |
| calibration 2020-2021 (minimum du cycle 25) | **4,5 %** | **11,9 %** | **19,6 %** |
| validation 2022-2023 (montée du cycle 25) | **12,3 %** | **28,0 %** | **42,5 %** |

En 2020-2021, les modèles annoncent un peu trop (forêt à 24 h : 13,4 % annoncés en moyenne pour
11,9 % observés), donc le calibrateur apprend à **baisser** les probabilités. En 2022-2023, ils
annoncent déjà trop peu (24,2 % pour 28,0 %), et la calibration aggrave cet écart (21,6 %). Ce
n'est pas un défaut de la méthode : le calibrateur reproduit fidèlement une période qui ne ressemble
pas à celle où il est utilisé.

## 4. Variante 2 : calibration hors échantillon sur tout le cycle 2010-2021

Pour chaque année de 2010 à 2021, le candidat est appris sur les autres années (zone d'exclusion de
H heures autour de l'année retirée, préparation refaite) et prédit l'année retirée. Les calibrateurs
sont appris sur ces 12 années de prédictions hors échantillon, qui couvrent un cycle solaire entier.
Le candidat final est appris sur 2010-2021, exactement comme à l'étape 10.

**Contrôle de cohérence** : V1 brut à 24 h redonne une PR AUC de **0,597**, contre 0,598 à l'étape 10
(ici par la logistique de scikit-learn, même objectif ; sortie complète :
[`sortie_calibration_croisee.txt`](sortie_calibration_croisee.txt)).

| Horizon | Candidat | ECE brute | ECE sigmoïde | ECE isotone | Brier brut | Brier sigmoïde | PR AUC brute | p̄ annoncée / taux réel |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 h | V1 | 0,017 | 0,017 | 0,017 | 0,0753 | 0,0753 | 0,577 | 0,117 / 0,123 |
| 6 h | V2-B | 0,254 | **0,018** | **0,012** | 0,1698 | **0,0770** | 0,558 | 0,377 → 0,119 / 0,123 |
| 6 h | V2-C | 0,012 | 0,012 | 0,015 | **0,0735** | 0,0735 | **0,593** | 0,117 / 0,123 |
| 6 h | V2-D | 0,019 | 0,015 | 0,014 | 0,0758 | 0,0756 | 0,575 | 0,113 / 0,123 |
| 24 h | V1 | 0,034 | 0,035 | 0,035 | 0,1628 | 0,1629 | 0,597 | 0,251 / 0,280 |
| 24 h | V2-A | 0,043 | 0,042 | 0,046 | 0,1635 | 0,1634 | 0,597 | 0,242 / 0,280 |
| 24 h | V2-B | 0,246 | **0,036** | **0,035** | 0,2309 | **0,1640** | 0,590 | 0,526 → 0,251 / 0,280 |
| 24 h | V2-C | 0,037 | 0,039 | 0,044 | **0,1592** | 0,1591 | **0,620** | 0,243 / 0,280 |
| 24 h | V2-D | 0,041 | 0,044 | 0,048 | 0,1644 | 0,1644 | 0,598 | 0,240 / 0,280 |
| 48 h | V1 | **0,056** | 0,061 | 0,067 | 0,2252 | 0,2255 | 0,625 | 0,370 / 0,425 |
| 48 h | V2-A | 0,082 | 0,083 | 0,089 | 0,2292 | 0,2291 | 0,623 | 0,343 / 0,425 |
| 48 h | V2-B | 0,160 | **0,060** | 0,064 | 0,2492 | **0,2259** | 0,621 | 0,580 → 0,367 / 0,425 |
| 48 h | V2-C | 0,080 | 0,077 | 0,081 | **0,2192** | 0,2189 | **0,657** | 0,345 / 0,425 |
| 48 h | V2-D | 0,081 | 0,099 | 0,102 | 0,2315 | 0,2316 | 0,625 | 0,346 / 0,425 |

**Résultat : calibrer sur tout le cycle ne dégrade plus rien, mais n'améliore rien non plus** (écarts
d'ECE ≤ 0,005 pour V1 et la forêt), sauf pour V2-B, que la calibration répare entièrement.

Graphiques : [`fiabilite_brute_24h.png`](graphiques/fiabilite_brute_24h.png) (et 6 h, 48 h),
[`calibration_2020_2021_V2-C_24h.png`](graphiques/calibration_2020_2021_V2-C_24h.png) et
[`calibration_croisee_V2-C_24h.png`](graphiques/calibration_croisee_V2-C_24h.png) (et 48 h ; V1 à 6 h).

## 5. Conclusions pour le problème D

1. **La forêt de production n'est pas mal calibrée sur ses propres années d'apprentissage.** Sur les
   prédictions hors échantillon 2010-2021, son ECE vaut 0,006 (6 h), 0,013 (24 h) et 0,018 (48 h),
   pour une probabilité moyenne égale au taux réel (17,8 % pour 17,5 % à 24 h). La sigmoïde apprise
   y est presque l'identité (pente 1,05, décalage 0,04) : un calibrateur n'a rien à corriger. Ce n'est pas le cas général des forêts : les feuilles d'au moins 25 (24 h) et
   100 (48 h) tranches, et le tirage de la moitié des données, limitent les probabilités extrêmes.
2. **Le vrai écart de calibration est une dérive.** En 2022-2023, tous les candidats sous-estiment
   (forêt à 48 h : 34,5 % annoncés pour 42,5 % observés ; points au-dessus de la diagonale sur les
   diagrammes). Un calibrateur figé, appris sur le passé, **ne peut pas** corriger un changement de
   régime qu'il n'a jamais vu. Calibré sur la mauvaise période (variante 1), il l'aggrave.
3. **La calibration fonctionne quand la déformation est systématique** : V2-B, pondéré, annonce 53 %
   à 24 h pour 28 % observés (ECE 0,246). Sigmoïde ou isotone le ramènent à 0,036. Le mécanisme est
   donc validé, il n'avait simplement rien à corriger sur les autres candidats.
4. **Sigmoïde plutôt qu'isotone** : à efficacité égale, la sigmoïde ne change pas le classement
   (PR AUC identique), alors que l'isotone fait perdre jusqu'à 0,04 de PR AUC (paliers) et
   sur-apprend sur 2 ans de données (variante 1).
5. **Décision de production : pas de calibrateur ajouté pour l'instant**, puisqu'il n'apporte aucun
   gain mesuré. On garde à la place :
   - le **diagramme de fiabilité** et l'ECE dans les métriques de suivi de chaque horizon ;
   - une **alerte de dérive** : écart entre probabilité moyenne annoncée et fréquence observée sur
     les dernières semaines (à préciser à l'étape 18) ;
   - un **ré-apprentissage** qui inclut les années récentes, plutôt qu'un calibrateur.
   Cette décision repose sur la validation seule, comme le demande le problème B. Le choix du modèle
   par horizon se fera à l'étape 17, sur la validation glissante.

## 6. Ce que l'étape montre sur les candidats (sans décider)

- **V2-C (forêt)** a la meilleure PR AUC aux **3 horizons**, y compris à 6 h (0,593 contre 0,577 pour
  V1), alors que la production garde la logistique à 6 h sur la foi du **test** (problème B). C'est à
  reprendre à l'étape 17.
- **V2-A (sans `f107`)** : même PR AUC que V1, mais calibration moins bonne à 48 h (ECE 0,082 contre
  0,056). `f107` suit le cycle solaire, ce qui aide justement le niveau de base à 48 h. L'étape 11
  ne regardait que la PR AUC ; **on garde `f107`**.
- **V2-D (gradient boosting)** n'apporte rien par rapport à la forêt sur ces données.
- **Petite anomalie à 48 h** : V1 annonce moins de 10 % pour 44 tranches, dont 52 % sont positives
  (forêt : 74 tranches, 22 %). Ces tranches ne sont pas encore examinées une par une ; l'hypothèse est
  celle de périodes calmes suivies d'un début soudain, que les variables ne peuvent pas annoncer
  48 h à l'avance. À vérifier.

## 7. Limites

- Une seule validation (2022-2023), et deux ans pendant la montée du cycle : les ECE dépendent de cette
  période. L'étape 17 reprendra les candidats sur la validation glissante.
- Les 10 classes de largeur fixe contiennent peu de tranches au-dessus de 0,7 : les points hauts des
  diagrammes sont moins précis (les classes de moins de 20 tranches ne sont pas tracées).
- Les données d'apprentissage utilisent le Kp définitif du GFZ et le vent OMNI (problème C) : en temps
  réel, l'écart de calibration peut être différent.
- V1 et V2-A passent par scikit-learn dans la variante 2 (même objectif, mêmes poids vérifiés par les
  tests de l'étape 9), pour des raisons de durée.
