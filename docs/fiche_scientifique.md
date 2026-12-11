# Fiche scientifique des 3 modèles AuroraCast (retour TP3, étape 6)

**Problématique** (fixée par Jérémie) : comment produire des prévisions probabilistes fiables d'événements géomagnétiques à plusieurs horizons, tout en garantissant la disponibilité temporelle des données et la calibration des probabilités ?

**Ce que le projet prédit.** Le projet prédit un **potentiel**, pas une aurore. L'événement prédit est « le Kp atteint 4 au moins une fois dans la fenêtre », c'est-à-dire une activité géomagnétique suffisante pour que des aurores soient possibles aux latitudes de Tromsø, Kiruna et Rovaniemi. Aucune donnée ne dit si une aurore a réellement été vue : aucune métrique ne porte sur des aurores observées. L'application combine ensuite ce potentiel avec des **conditions favorables** (nuit noire, ciel dégagé), sans jamais annoncer une aurore vue ou garantie.

Sources de vérité : vue `v_training_kp` ([sql/schema.sql](../sql/schema.sql)), [src/auroracast/model/train.py](../src/auroracast/model/train.py), [config.json](../src/auroracast/model/config.json). Chiffres : modèles du 07/12/2026 à 23:51 UTC (branche `models`, `metrics_{6,24,48}h.json`).

## 1. Résumé par horizon

| | Modèle 6 h | Modèle 24 h | Modèle 48 h |
| --- | --- | --- | --- |
| Cible | `aurora_kp4_6h` | `aurora_kp4_24h` | `aurora_kp4_48h` |
| Fenêtre future | 2 tranches de 3 h | 8 tranches | 16 tranches |
| Algorithme | régression logistique | forêt aléatoire | forêt aléatoire |
| Positifs (apprentissage / validation / test) | 7,8 % / 12,3 % / 15,8 % | 17,5 % / 28,0 % / 31,9 % | 27,2 % / 42,5 % / 45,8 % |
| Seuil d'alerte (F1 maximal sur la validation) | 0,21 | 0,30 | 0,27 |
| Sert dans l'application pour | h+0 à h+5 | h+6 à h+23 | h+24 à h+47 |

## 2. Instant de référence et fenêtre future

```
        tranche t (3 h)          fenêtre future de H heures
   |-------------------------|=====================================|
   t                    t + 3 h = émission                    t + 3 h + H
   variables : uniquement des mesures antérieures à t + 3 h
   cible : vrai si Kp >= 4 dans AU MOINS UNE des H/3 tranches de la fenêtre
```

- **Instant de référence (émission)** : la fin de la tranche, `issued_at = time_utc + 3 h`. Une ligne de la vue correspond à une tranche de 3 h, alignée sur les tranches officielles du Kp (00, 03, …, 21 h UTC).
- **Fenêtre future** : les 2, 8 ou 16 tranches qui suivent l'émission, soit 6, 24 ou 48 h. La cible ne vise **pas un instant précis** : elle porte sur le **maximum** du Kp dans toute la fenêtre (`max(kp) ≥ 4`).
- **Cible manquante** : si la fenêtre n'est pas entièrement connue (`count(kp) < n`), la cible est vide. C'est le cas des dernières tranches, gardées pour la prévision du jour.
- ✅ **Problème E (corrigé à l'étape 7)** : la vue comptait les tranches en **lignes** et non en heures. Quand des tranches de Kp manquaient, la fenêtre débordait au-delà de l'horizon (26 cibles lors de la coupure de novembre, voir [azure/preuves/coupure/](../azure/preuves/coupure/README.md)). Les fenêtres sont maintenant en heures, et une fenêtre incomplète rend la cible NULL.

## 3. Classes

| Classe | Définition | Lecture |
| --- | --- | --- |
| Positive (1) | Kp ≥ 4 au moins une fois dans la fenêtre | potentiel d'aurore aux latitudes visées |
| Négative (0) | Kp ≤ 3,67 pendant toute la fenêtre | potentiel faible |

- La part de positifs **augmente avec l'horizon**, puisqu'une fenêtre plus longue a plus de chances de contenir un Kp ≥ 4. Elle **varie aussi dans le temps** avec le cycle solaire : la validation 2022-2023 et le test 2024+ sont plus actifs que l'apprentissage 2010-2021, qui contient le minimum solaire de 2019-2020.
- Aucune pondération des classes (`class_weight = None`). Le déséquilibre est traité par le choix des métriques (PR AUC, Brier) et par un seuil d'alerte choisi sur la validation.
- Le Kp vient du GFZ (définitif ou provisoire) et, pour les jours que le GFZ n'a pas encore publiés, du Kp observé NOAA (`noaa_estimated`). Le Kp prend les valeurs 0, 0,33, 0,67, 1, … : le seuil « ≥ 4 » commence donc à 4,00.

## 4. Variables (12, identiques pour les 3 horizons)

| Variable | Définition | Fenêtre, par rapport à l'émission | Source |
| --- | --- | --- | --- |
| `kp` | Kp de la tranche | dernière tranche | GFZ, puis NOAA |
| `kp_mean_24h`, `kp_max_24h` | moyenne et maximum du Kp | 24 dernières heures (`t − 21 h` à `t`) | GFZ, puis NOAA |
| `kp_max_24h_27d` | `kp_max_24h` 27 jours plus tôt (rotation du Soleil) | il y a 27 jours | GFZ, puis NOAA |
| `bz_mean_3h`, `bt_mean_3h` | moyenne de Bz (GSM) et de Bt | 3 dernières heures | OMNI, puis NOAA RTSW |
| `bz_min_6h` | minimum de Bz | 6 dernières heures | OMNI, puis NOAA RTSW |
| `speed_mean_6h`, `density_mean_6h` | vitesse et densité moyennes du vent solaire | 6 dernières heures | OMNI, puis NOAA RTSW |
| `f107` | flux radio solaire F10.7 observé | dernière valeur datée de 2 à 5 jours avant la tranche (délai de publication, étape 7) | GFZ |
| `doy_sin`, `doy_cos` | saison : sinus et cosinus du jour de l'année | calcul | — |

- **Disponibilité réelle (problème C)** : l'historique utilise le Kp **définitif** du GFZ et le vent solaire **OMNI** retraité, publiés plusieurs jours ou semaines plus tard. En temps réel, on ne dispose que du Kp provisoire NOAA et du vent solaire RTSW. Tableau de disponibilité et écart mesuré : [disponibilite_variables.md](disponibilite_variables.md). Le Kp NOAA dépasse le Kp définitif de 0,21 en moyenne (écart absolu moyen 0,30). L'écart OMNI / RTSW reste à mesurer.
- **`f107`** est vide depuis le 31/10/2026 : le GFZ n'est collecté qu'à la main (étape 5).
- La configuration en service garde les 12 variables pour les 3 horizons. L'optimisation (`tune.py`) teste aussi une élimination descendante : elle retire les variables dont l'absence coûte moins de 0,002 de PR AUC sur la validation. Le réglage adopté le 20/11 garde les 12 variables.

## 5. Préparation

Le pipeline scikit-learn est le même à l'apprentissage et à la prévision :

Depuis le 11/12/2026 (étape 17), les 3 horizons utilisent une forêt aléatoire :

| Étape | Forêt aléatoire (6, 24 et 48 h) |
| --- | --- |
| 1. Sélection | `SelectColumns` : variables de `config.json` |
| 2. Valeurs manquantes | `SimpleImputer(strategy="median")`, médiane de l'apprentissage |
| 3. Mise à l'échelle | aucune (inutile pour des arbres) |
| 4. Modèle | `RandomForestClassifier` |

La régression logistique (même pipeline, avec `StandardScaler`) reste disponible par `config.json` ; elle servait à 6 h jusqu'au 11/12.

- **Bornes physiques** appliquées à la transformation : les valeurs hors bornes sont retirées. Les trous de vent solaire de **2 h au plus** sont interpolés et marqués `interpolated`.
- ⚠️ L'imputation par la médiane est **silencieuse** : pendant une coupure, le modèle prévoit avec un vent solaire « médian » inventé (étape 5). Les états de fraîcheur sont prévus à l'étape 18.

## 6. Périodes

| Période | Dates | Tranches (cible connue) | Rôle |
| --- | --- | --- | --- |
| Apprentissage | 01/01/2010 → 31/12/2021 | 35 064 | ajuster le modèle |
| Validation | 01/01/2022 → 31/12/2023 | 5 840 | choisir le seuil d'alerte ; choix des réglages |
| Validation glissante | années 2018 à 2023, chacune prédite par un modèle appris sur tout ce qui précède (étape 17, `tp7/matrice.py`) | — | choix de l'algorithme et du seuil d'alerte |
| Test | 01/01/2024 → dernière cible connue (07/12 12:00, 06/12 18:00, 05/12 18:00 selon l'horizon) | 8 543 / 8 537 / 8 529 | mesure finale |
| Production | 2010 → dernière cible connue | 49 447 / 49 441 / 49 433 | modèle en service, réappris chaque jour avec les mêmes réglages |

- ✅ **Problème A (corrigé à l'étape 7)** : il n'y avait aucune zone d'exclusion entre les périodes. Les tranches des H dernières heures avant le 01/01/2022 et avant le 01/01/2024 sont maintenant retirées : leur cible tombait dans la période suivante. Les effectifs du § 6 datent d'avant cette correction.
- ✅ **Problème B (protocole corrigé à l'étape 17)** : le test 2024+ avait servi à garder la régression logistique à 6 h. Les choix sont maintenant faits sur la validation glissante 2018-2023, figés dans `tp7/decision.json` (commit 46c0f33) **avant** une lecture unique du test, et `tp7/test_final.py` refuse une décision retouchée. Le test ayant déjà été vu en novembre, seul un test prospectif (données après le 08/12/2026) est réellement vierge.
- Le modèle en service est appris sur toutes les données, **test compris**. Les notes du test décrivent donc le modèle 2010-2021 aux mêmes réglages, et non exactement le modèle en service.

## 7. Hyperparamètres (`config.json`, adopté le 11/12/2026, étape 17)

| Horizon | Algorithme | Réglages |
| --- | --- | --- |
| 6 h | forêt aléatoire | 100 arbres, `max_samples = 0,5`, `min_samples_leaf = 25`, `max_features = "sqrt"`, `random_state = 0` (logistique jusqu'au 11/12) |
| 24 h | forêt aléatoire | 100 arbres, `max_samples = 0,5`, `min_samples_leaf = 25`, `max_features = "sqrt"`, `random_state = 0` |
| 48 h | forêt aléatoire | 100 arbres, `max_samples = 0,5`, `min_samples_leaf = 100`, `max_features = "sqrt"`, `random_state = 0` |

- **Grilles explorées** (`tune.py`) : pour la logistique, `C` de 0,01 à 10, pénalité L1 ou L2, avec ou sans pondération des classes ; pour la forêt, taille minimale des feuilles et part des variables par nœud. Un gradient boosting par histogrammes a aussi été comparé.
- **Critère** (étape 17, écrit avant les résultats) : PR AUC moyenne des 6 années de validation glissante ; à moins de 0,005, le plus petit Brier, puis le modèle le plus simple. À 6 h, forêt et boosting étaient ex aequo ; le Brier a départagé.
- **Seuil d'alerte** : **figé** dans `config.json` (`seuil_alerte` : 0,31 à 6 h, 0,26 à 24 h, 0,30 à 48 h), maximum du F1 sur les 6 années de validation glissante réunies ; il n'est plus recalculé à chaque entraînement (avant le 11/12 : F1 maximal sur 2022-2023 seules). Dans l'application, l'activité est « forte » au-dessus du seuil, « possible » au-dessus de la moitié du seuil, et « faible » en dessous.
- **Contrôle de mise en service** : si le ROC AUC du test passe sous 0,70, rien n'est enregistré et l'ancien modèle reste en service.

## 8. Résultats actuels et références

> Tableau ci-dessous : réglage du 20/11 (logistique à 6 h). Résultats du réglage du 11/12 : `tp7/rapport.md` (test 2024+ : PR AUC 0,72 / 0,72 / 0,74 ; F1 0,64 / 0,65 / 0,67 aux seuils figés).

PR AUC, avec le score de Brier entre parenthèses (plus bas = meilleur). Les chiffres du test sont donnés pour information : le test n'est plus final (B).

| Horizon | Modèle (validation) | Persistance (validation) | Climatologie (validation) | Modèle (test) |
| --- | --- | --- | --- | --- |
| 6 h | **0,576** (0,075) | 0,241 (0,237) | 0,145 (0,110) | 0,726 (0,075) |
| 24 h | **0,619** (0,159) | 0,379 (0,289) | 0,315 (0,211) | 0,723 (0,152) |
| 48 h | **0,656** (0,220) | 0,503 (0,360) | 0,470 (0,267) | 0,744 (0,204) |

- **Persistance** : alerte si le Kp a atteint 4 dans les 24 dernières heures. **Climatologie** : fréquence des positifs par mois sur 2010-2021.
- Variables les plus influentes : à 6 h, `kp` (coefficient +0,93 sur variables réduites), `bt_mean_3h` (+0,59), `speed_mean_6h` (+0,48) et `bz_mean_3h` (−0,39, un Bz orienté au sud favorise l'activité) ; à 24 h, `kp` (importance 0,24), `bt_mean_3h` (0,15) et `kp_mean_24h` (0,11).
- ⚠️ **Problème D** : la calibration des probabilités n'a pas été vérifiée (courbes de calibration, Brier décomposé), en particulier celle des forêts aléatoires. Le Brier de la validation est plus mauvais à 48 h qu'à 6 h, en partie parce que la part de positifs y est plus élevée. Correction prévue à l'étape 16.

## 9. Limites connues et suite

| Limite | Correction | Étape |
| --- | --- | --- |
| A : pas de zone d'exclusion entre les périodes | ✅ H dernières heures retirées avant chaque coupure | 7 (fait) |
| B : test déjà consulté | décisions sur la validation glissante uniquement | 17 |
| C : Kp définitif et OMNI au lieu des données disponibles en temps réel | ✅ tableau et écart Kp mesurés ; écart OMNI / RTSW à mesurer | 7 (en partie) |
| D : calibration non vérifiée | calibration sigmoïde ou isotone sur une période distincte | 16 |
| E : fenêtres de la vue comptées en lignes | ✅ fenêtres en heures, cible NULL si la fenêtre est incomplète | 7 (fait) |
| Imputation silencieuse pendant une coupure | états DATA_OK, DATA_STALE, DATA_INCOMPLETE, PREDICTION_UNAVAILABLE | 18 |
| Pas de vérité terrain sur les aurores | on prédit un potentiel ; textes de l'application reformulés | 6 (fait) |
