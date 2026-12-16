# Modèle Kp ≥ 4 dans les 6 h

Entraîné le 2026-12-16 19:55 UTC. Seuil d'alerte (figé dans config.json) : **0.31**. Modèle en service appris sur 49513 tranches (jusqu'au 2026-12-16).

| Période | Méthode | ROC AUC | PR AUC | Brier | Précision | Rappel | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | modele | 0.872 | 0.596 | 0.073 | 0.567 | 0.531 | 0.548 |
| validation | persistance | 0.726 | 0.241 | 0.237 | 0.297 | 0.678 | 0.413 |
| validation | climatologie | 0.551 | 0.145 | 0.110 | 0.142 | 0.386 | 0.208 |
| test | modele | 0.909 | 0.720 | 0.076 | 0.620 | 0.675 | 0.647 |
| test | persistance | 0.760 | 0.321 | 0.236 | 0.375 | 0.755 | 0.501 |
| test | climatologie | 0.540 | 0.171 | 0.138 | 0.183 | 0.396 | 0.250 |

Importance des variables dans la forêt aléatoire (somme = 1) :

| Variable | Importance |
| --- | --- |
| kp | 0.359 |
| bt_mean_3h | 0.126 |
| kp_max_24h | 0.096 |
| bz_min_6h | 0.093 |
| kp_mean_24h | 0.093 |
| bz_mean_3h | 0.072 |
| speed_mean_6h | 0.063 |
| density_mean_6h | 0.034 |
| doy_cos | 0.019 |
| doy_sin | 0.018 |
| kp_max_24h_27d | 0.014 |
| f107 | 0.014 |

Dernière tranche (2026-12-16 06:00 UTC) : probabilité **4%** → pas d’alerte.

# Modèle Kp ≥ 4 dans les 24 h

Entraîné le 2026-12-16 19:55 UTC. Seuil d'alerte (figé dans config.json) : **0.26**. Modèle en service appris sur 49501 tranches (jusqu'au 2026-12-15).

| Période | Méthode | ROC AUC | PR AUC | Brier | Précision | Rappel | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | modele | 0.763 | 0.619 | 0.159 | 0.529 | 0.630 | 0.575 |
| validation | persistance | 0.642 | 0.379 | 0.290 | 0.483 | 0.485 | 0.484 |
| validation | climatologie | 0.546 | 0.315 | 0.212 | 0.309 | 0.638 | 0.416 |
| test | modele | 0.827 | 0.722 | 0.151 | 0.574 | 0.752 | 0.651 |
| test | persistance | 0.681 | 0.457 | 0.276 | 0.565 | 0.565 | 0.565 |
| test | climatologie | 0.548 | 0.344 | 0.235 | 0.341 | 0.629 | 0.442 |

Importance des variables dans la forêt aléatoire (somme = 1) :

| Variable | Importance |
| --- | --- |
| kp | 0.249 |
| bt_mean_3h | 0.151 |
| kp_mean_24h | 0.103 |
| kp_max_24h | 0.095 |
| bz_min_6h | 0.074 |
| speed_mean_6h | 0.063 |
| density_mean_6h | 0.062 |
| bz_mean_3h | 0.051 |
| doy_sin | 0.042 |
| doy_cos | 0.039 |
| f107 | 0.038 |
| kp_max_24h_27d | 0.033 |

Dernière tranche (2026-12-16 06:00 UTC) : probabilité **19%** → pas d’alerte.

# Modèle Kp ≥ 4 dans les 48 h

Entraîné le 2026-12-16 19:55 UTC. Seuil d'alerte (figé dans config.json) : **0.30**. Modèle en service appris sur 49485 tranches (jusqu'au 2026-12-14).

| Période | Méthode | ROC AUC | PR AUC | Brier | Précision | Rappel | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | modele | 0.692 | 0.656 | 0.220 | 0.554 | 0.666 | 0.605 |
| validation | persistance | 0.610 | 0.503 | 0.360 | 0.615 | 0.408 | 0.491 |
| validation | climatologie | 0.551 | 0.470 | 0.266 | 0.427 | 0.836 | 0.565 |
| test | modele | 0.756 | 0.744 | 0.204 | 0.607 | 0.767 | 0.678 |
| test | persistance | 0.627 | 0.545 | 0.358 | 0.653 | 0.456 | 0.537 |
| test | climatologie | 0.540 | 0.478 | 0.280 | 0.470 | 0.871 | 0.611 |

Importance des variables dans la forêt aléatoire (somme = 1) :

| Variable | Importance |
| --- | --- |
| kp | 0.239 |
| bt_mean_3h | 0.141 |
| kp_mean_24h | 0.105 |
| kp_max_24h | 0.100 |
| density_mean_6h | 0.070 |
| f107 | 0.065 |
| bz_min_6h | 0.065 |
| doy_cos | 0.047 |
| doy_sin | 0.046 |
| speed_mean_6h | 0.044 |
| kp_max_24h_27d | 0.041 |
| bz_mean_3h | 0.039 |

Dernière tranche (2026-12-16 06:00 UTC) : probabilité **26%** → pas d’alerte.
