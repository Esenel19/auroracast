# Disponibilité temporelle des 12 variables et zone d'exclusion (retour TP3, étape 7)

Cette étape corrige les problèmes **A** (pas de zone d'exclusion), **C** (données disponibles en temps réel) et **E** (fenêtres comptées en lignes) de [retour_prof_tp3.md](retour_prof_tp3.md).

**Mesures** : [`scripts/mesure_disponibilite.py`](../scripts/mesure_disponibilite.py), résultat dans [`disponibilite/mesures.json`](disponibilite/mesures.json). Elles portent sur 93 collectes NOAA archivées du 26/10 au 08/12/2026 (branche `raw-data`) et sur une collecte GFZ faite le 08/12 à 13:28 UTC.

## 1. Instant d'émission

La prévision de la tranche `t` est émise à **`t + 3 h`**, à la fin de la tranche. La collecte planifiée tourne à **h:17**, soit 17 minutes après la fin de chaque tranche, ce qui laisse le temps à la NOAA de publier le Kp de la tranche qui vient de finir (voir § 2). En pratique, la prévision est donc disponible à `t + 3 h 17` et n'utilise que des données publiées avant cet instant.

## 2. Délais de publication mesurés

| Source | Donnée | Délai mesuré | Lecture |
| --- | --- | --- | --- |
| NOAA `kp_observed` | Kp estimé de la tranche | dernière tranche disponible **0,16 h** (10 min) au plus tôt après sa fin ; jamais plus de 3,1 h à une collecte | publié dans les minutes qui suivent la fin de la tranche ; **aucune révision** sur 366 tranches vues plusieurs fois |
| NOAA RTSW | vent solaire à la minute (Bz, Bt, vitesse, densité) | **5 min** en médiane (au plus 34 min) | quasi temps réel, mais seulement **24 h** en ligne (étape 5) |
| GFZ | Kp provisoire (nowcast) | dernière tranche vieille de 13,5 h à la collecte | utilisable en temps réel, avec retard |
| GFZ | Kp **définitif** | **37,7 jours** (définitif jusqu'au 31/10 le 08/12) | **jamais disponible en temps réel** |
| GFZ | F10.7 observé du jour J (mesuré à 20 h UTC) | valeur du 07/12 présente le 08/12 à 13:28 (1,6 jour après J 00:00) | publié au plus tard le lendemain ; heure exacte inconnue |
| OMNI | vent solaire horaire retraité | dernière heure valide le 13/10, pour une collecte du 27/10 : **au moins 14 jours** | **jamais disponible en temps réel** |

## 3. Tableau de disponibilité des 12 variables

| Variable | Apprentissage 2010 → aujourd'hui | Temps réel (prévision du jour) | Disponible à l'émission ? | Écart mesuré entre les deux |
| --- | --- | --- | --- | --- |
| `kp` | Kp GFZ **définitif** (provisoire sur les 5 dernières semaines) | Kp NOAA **estimé** | ✅ 10 min après la fin de la tranche | NOAA − GFZ définitif : **+0,21** en moyenne, **0,30** d'écart absolu moyen, 2,0 au plus (104 tranches, 19/10 → 31/10) |
| `kp_mean_24h`, `kp_max_24h` | idem, 8 tranches (`t − 21 h` à `t`) | idem | ✅ | même écart, moyenné sur 24 h |
| `kp_max_24h_27d` | idem, 27 jours plus tôt | Kp GFZ provisoire ou NOAA | ✅ | négligeable (donnée ancienne) |
| `bz_mean_3h`, `bt_mean_3h` | **OMNI** (calé sur l'onde de choc terrestre), puis RTSW après la dernière heure OMNI | **RTSW** (mesuré au point L1, sans décalage dans le temps) | ✅ 5 min | ⏳ **non mesurable aujourd'hui** : aucune période commune OMNI / RTSW archivée, et OMNI injoignable le 08/12 |
| `bz_min_6h`, `speed_mean_6h`, `density_mean_6h` | idem, sur 6 h | RTSW | ✅ | ⏳ idem |
| `f107` | F10.7 GFZ | F10.7 GFZ | ⚠️ avant correction, la valeur de J servait dès `J + 1 j` à 00 h, soit avant sa publication certaine | **corrigé** : valeur datée de 2 à 5 jours avant la tranche |
| `doy_sin`, `doy_cos` | calcul | calcul | ✅ | aucun |

**Accord sur l'événement Kp ≥ 4** (c'est ce qui compte pour la cible) :
- 104 tranches où le GFZ est définitif : 7 tranches à Kp ≥ 4 de chaque côté, **6 en commun**, 1 vue seulement par la NOAA et 1 seulement par le GFZ ;
- 266 tranches où le GFZ est provisoire (01/11 → 07/12) : **5 sur 5** en commun.

**Lecture.** Le Kp NOAA du temps réel surestime légèrement le Kp définitif utilisé pour l'apprentissage, d'environ un tiers de cran. Une tranche à la limite (3,67 contre 4,00) peut donc changer de classe. Cette mesure ne porte que sur 6 semaines, avec peu d'événements : à refaire sur une période plus longue au fil de la collecte.

**À compléter** : relancer la collecte OMNI (workflow `backfill.yml`) quand le site SPDF répond, puis comparer OMNI et RTSW sur la période commune (Bz, vitesse, densité, décalage dans le temps de l'ordre de 30 à 60 min entre le point L1 et la Terre).

## 4. Zone d'exclusion entre les périodes (problème A)

La cible de la tranche `t` porte sur les tranches qui commencent de `t + 3 h` à `t + h`. Une tranche placée moins de `h` heures avant une coupure a donc sa cible **dans la période suivante**.

[`train.split`](../src/auroracast/model/train.py) retire désormais ces tranches, comme le faisait déjà la validation glissante de `tune.py` :

| Horizon | Retirées avant le 01/01/2022 (apprentissage) | Retirées avant le 01/01/2024 (validation) |
| --- | --- | --- |
| 6 h | 2 tranches | 2 tranches |
| 24 h | 8 tranches | 8 tranches |
| 48 h | 16 tranches | 16 tranches |

Test : `tests/test_model.py::test_split_exclusion_zone`. Pour chaque horizon, il vérifie qu'aucune cible d'apprentissage n'atteint la validation, ni aucune cible de validation le test.

## 5. Fenêtres de la vue en heures (problème E)

Dans [`v_training_kp`](../sql/schema.sql), les fenêtres sont maintenant en **heures** (`RANGE BETWEEN INTERVAL '3 hours' FOLLOWING AND INTERVAL '24 hours' FOLLOWING`, etc.), et non plus en lignes :

- si des tranches manquent, le compte `n6`, `n24` ou `n48` n'est plus complet et **la cible devient NULL**, au lieu de sauter par-dessus le trou (avant : jusqu'à 138 h au lieu de 48 h, voir [azure/preuves/coupure/](../azure/preuves/coupure/README.md)) ;
- `kp_mean_24h` et `kp_max_24h` couvrent toujours 24 h exactement, même juste après un trou.

Test d'intégration : `tests/test_warehouse.py::test_training_view_hole_never_stretches_the_horizon`. Il s'exécute dans la CI sur une vraie base PostgreSQL 16.

## 6. Autres corrections de cette étape

- **Heures de vent solaire sans mesure** : elles sont maintenant étiquetées `absent`, et non plus `noaa_rtsw`. Rejouée sur la coupure de novembre : 239 heures `absent`. Test : `tests/test_transform.py::test_rtsw_hour_without_any_measure_is_absent`.
- **F10.7** : décalé d'un jour de plus dans la vue (§ 3).

## 7. Ce qui reste

| Point | Étape |
| --- | --- |
| Comparer OMNI et RTSW sur une période commune | à refaire dès qu'OMNI répond |
| Planifier le GFZ (Kp provisoire et F10.7) dans une tâche Azure : `f107` est vide depuis le 31/10 | nécessite ton accord (nouvelle tâche Azure) |
| Lire le fichier journalier NOAA (`daily_geomag_text`) pour combler les trous de Kp | étape 13 (scénario coupure de collecte) |
| Mesurer l'effet sur les notes : modèle appris sur des variables « temps réel » contre « définitives » | étapes 16 et 17 |
