# Coupure de la collecte du 05/11 06:50 au 16/11 06:33 UTC (retour TP3, étape 5)

**Période** : 263,7 h sans aucun passage de la collecte planifiée GitHub, entre le passage du 05/11 06:50 et celui du 16/11 06:33. La mise à jour GHCNh quotidienne s'est aussi arrêtée, du 05/11 13:29 au 16/11 13:59.
**Branche analysée** : `raw-data` au commit `69d5b95b6220f95b0f3552c715a676a6fb71e8ed`.
**Mesure reproductible** : [`azure/analyse_coupure.py`](../../analyse_coupure.py), dont le résultat est dans [`analyse_coupure.json`](analyse_coupure.json). Le script reconstruit les tables avec le code de transformation réel (`auroracast.transform.space_weather`) et reproduit les fenêtres de la vue `v_training_kp`. Tests : `tests/test_analyse_coupure.py`.

Cette coupure est antérieure à la mise en service d'Azure (20/11). La comparaison de régularité ([`../comparaison/`](../comparaison/README.md)) montre que la planification GitHub a encore laissé 3 trous de plus de 20 h après cette date, et la planification Azure aucun.

## 1. Sources touchées : ce qui est perdu, ce qui est récupérable

| Source | Profondeur du fichier en ligne | Effet de la coupure | Récupérable ? |
| --- | --- | --- | --- |
| Vent solaire NOAA RTSW, à la minute (`solar_wind_mag`, `solar_wind_plasma`) | environ 24 h | La reprise du 16/11 06:33 ne remonte qu'au 15/11 06:32. **239 h sans vent solaire**, du 05/11 07:00 au 15/11 05:00. | **Non** depuis la NOAA temps réel. Seulement plus tard par OMNI (dernière heure archivée : 13/10), qui est une donnée **retraitée**, différente de celle disponible en temps réel (problème C). |
| Kp observé NOAA (`kp_observed`) | 7 jours | La reprise remonte au 09/11 00:00. **30 tranches de 3 h sans Kp**, du 05/11 06:00 au 08/11 21:00. | **Oui**, de deux façons : le fichier NOAA des indices journaliers (`daily_geomag_text`, 30 jours), **déjà archivé le 16/11** mais pas encore lu par la transformation, et le Kp du GFZ (collecte manuelle, dernière tranche archivée : 26/10 21:00). |
| Prévisions Kp NOAA (`kp_forecast`) | 3 jours à venir | Aucune prévision émise pendant la coupure n'est archivée. | **Non** : une prévision passée n'est pas republiée. |
| Prévisions météo MET Norway | prévision courante seulement | Aucun fichier du 06/11 au 15/11 (3 seulement le 05/11). | **Non**, pour la même raison. |
| Observations GHCNh (Kiruna, Rovaniemi, Tromsø) | fichier annuel | La mise à jour du 16/11 a rapatrié les 05-09/11 et les 12-14/11 (Kiruna : 33 à 51 observations par jour). | **En partie** : les 10 et 11/11 manquaient à la source le 16/11, et les mises à jour suivantes ne renvoient que les nouvelles lignes. À revérifier par une reprise complète. |
| Alertes et prévision à 3 jours NOAA (texte) | courant seulement | Non archivées pendant la coupure. | Non. Elles ne servent pas au modèle. |

## 2. Effet sur les variables du modèle

Mesuré sur les 88 tranches de 3 h de la coupure, avec les fenêtres de la vue (`analyse_coupure.json`) :

| Variable | Tranches vides (sur 88) | Cause |
| --- | --- | --- |
| `kp`, `kp_mean_24h`, `kp_max_24h` | 30 (lignes absentes) | trou du Kp observé |
| `kp_max_24h_27d` | 30 tranches vides **27 jours plus tard** (02/12 → 05/12) | même trou, vu avec 27 jours de décalage |
| `bz_mean_3h`, `bt_mean_3h` | 79 | trou du vent solaire |
| `bz_min_6h`, `speed_mean_6h`, `density_mean_6h` | 78 | trou du vent solaire |
| `f107` | toutes, et déjà **depuis le 31/10** | sans lien avec la coupure : le GFZ n'est collecté qu'à la main (dernière valeur 26/10), et la vue n'accepte qu'une valeur de moins de 5 jours |
| `doy_sin`, `doy_cos` | 0 | calculées |

À l'entraînement comme à la prévision, les valeurs vides sont **remplacées par la médiane** (`SimpleImputer`) sans avertissement. Un modèle interrogé pendant la coupure aurait donc répondu avec un vent solaire « médian » inventé.

## 3. Effet sur les cibles et les horizons : une erreur de la vue

La vue compte les tranches à venir en **lignes** (`ROWS BETWEEN 1 FOLLOWING AND n FOLLOWING`), et non en heures. Quand 30 tranches manquent, « les 2, 8 ou 16 tranches suivantes » sautent par-dessus le trou :

| Cible | Tranches mal étiquetées | Fenêtre réellement regardée (au lieu de l'horizon) |
| --- | --- | --- |
| `aurora_kp4_6h` | 2 (05/11 00:00 et 03:00) | jusqu'à **96 h** au lieu de 6 h |
| `aurora_kp4_24h` | 8 (04/11 06:00 → 05/11 03:00) | jusqu'à **114 h** au lieu de 24 h |
| `aurora_kp4_48h` | 16 (03/11 06:00 → 05/11 03:00) | jusqu'à **138 h** au lieu de 48 h |
| `kp_mean_24h`, `kp_max_24h` | 7 (09/11 00:00 → 18:00) | jusqu'à **114 h** en arrière au lieu de 24 h |

Le contrôle `count(kp) = n` de la vue ne protège pas contre cette erreur, puisque les n lignes existent bien.

**L'épisode perdu était justement un épisode positif.** Le fichier des indices journaliers archivé le 16/11 donne un Kp de **5,33 le 07/11 à 18:00**, puis 4,00 à 21:00 et 5,00 le 08/11 à 00:00 (orage géomagnétique de niveau G1). Les tranches dont la cible contenait cet épisode sont absentes de la table. Les cibles voisines ont été calculées sur une mauvaise fenêtre. En temps réel, aucune prévision fiable n'a été produite pendant cette période de conditions favorables.

## 4. Disponibilité réelle et données récupérées après coup

- Ce qui est récupérable après coup (Kp du GFZ ou du fichier journalier, vent solaire OMNI, GHCNh) **ne l'était pas au moment où la prévision aurait dû être faite**. Combler la table d'entraînement avec ces valeurs est acceptable pour l'apprentissage, à condition de **marquer la source** (`gfz`, `noaa_dgd`, `omni`), comme le prévoit le tableau de disponibilité de l'étape 7.
- En revanche, une évaluation qui imite le temps réel doit considérer la période comme **sans prévision possible** (`DATA_STALE` ou `PREDICTION_UNAVAILABLE`, étape 18), et non comme une période prévue avec des valeurs reconstituées.
- Les heures vides du vent solaire sont étiquetées `noaa_rtsw` au lieu de `absent` : `rtsw_hourly` crée une ligne pour chaque heure du trou, puis marque la source avant que la grille horaire ne le fasse. Le trou n'est donc pas visible dans la colonne `source`.

## 5. Corrections à prévoir (aucune n'est appliquée ici)

| Correction | Étape de la fiche |
| --- | --- |
| Vue : fenêtres en **heures** (`RANGE`) ou grille continue de tranches, pour que la cible porte toujours sur 6, 24 ou 48 h ; cible vide si une tranche manque | 7 (zone d'exclusion et disponibilité) |
| Lire `daily_geomag_text` pour combler les trous de Kp observé, avec la source `noaa_dgd` | 7 |
| Planifier le GFZ (Kp et F10.7) dans une tâche Azure : `f107` est vide depuis le 31/10 | 7 |
| Étiqueter `absent` les heures de vent solaire sans mesure | 7 |
| Ne plus remplacer silencieusement le vent solaire par la médiane en prévision : état de fraîcheur par horizon | 18 |
| Scénario « coupure de collecte » rejoué avec cette période réelle | 13 et 19 |
