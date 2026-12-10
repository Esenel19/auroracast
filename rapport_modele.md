# Modèle Kp ≥ 4 dans les 6 h

Entraîné le 2026-12-10 09:11 UTC. Seuil d'alerte (choisi sur la validation) : **0.25**. Modèle en service appris sur 49463 tranches (jusqu'au 2026-12-09).

| Période | Méthode | ROC AUC | PR AUC | Brier | Précision | Rappel | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | modele | 0.867 | 0.576 | 0.075 | 0.522 | 0.582 | 0.550 |
| validation | persistance | 0.726 | 0.241 | 0.237 | 0.297 | 0.678 | 0.413 |
| validation | climatologie | 0.551 | 0.145 | 0.110 | 0.142 | 0.386 | 0.208 |
| test | modele | 0.906 | 0.726 | 0.075 | 0.573 | 0.732 | 0.643 |
| test | persistance | 0.759 | 0.322 | 0.238 | 0.375 | 0.755 | 0.501 |
| test | climatologie | 0.538 | 0.171 | 0.139 | 0.183 | 0.396 | 0.250 |

Coefficients du modèle évalué (variables centrées-réduites : comparables entre elles) :

| Variable | Coefficient |
| --- | --- |
| constante | -3.893 |
| kp | +0.936 |
| kp_mean_24h | +0.198 |
| kp_max_24h | +0.015 |
| kp_max_24h_27d | +0.162 |
| bz_mean_3h | -0.387 |
| bz_min_6h | +0.120 |
| bt_mean_3h | +0.589 |
| speed_mean_6h | +0.476 |
| density_mean_6h | +0.370 |
| f107 | +0.002 |
| doy_sin | -0.046 |
| doy_cos | -0.051 |

Dernière tranche (2026-12-10 00:00 UTC) : probabilité **2%** → pas d’alerte.

# Modèle Kp ≥ 4 dans les 24 h

Entraîné le 2026-12-10 09:11 UTC. Seuil d'alerte (choisi sur la validation) : **0.28**. Modèle en service appris sur 49451 tranches (jusqu'au 2026-12-09).

| Période | Méthode | ROC AUC | PR AUC | Brier | Précision | Rappel | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | modele | 0.763 | 0.619 | 0.159 | 0.551 | 0.603 | 0.576 |
| validation | persistance | 0.642 | 0.379 | 0.290 | 0.483 | 0.485 | 0.484 |
| validation | climatologie | 0.546 | 0.315 | 0.212 | 0.309 | 0.638 | 0.416 |
| test | modele | 0.826 | 0.722 | 0.152 | 0.592 | 0.727 | 0.653 |
| test | persistance | 0.680 | 0.458 | 0.278 | 0.565 | 0.565 | 0.565 |
| test | climatologie | 0.545 | 0.344 | 0.237 | 0.341 | 0.629 | 0.442 |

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

Dernière tranche (2026-12-10 00:00 UTC) : probabilité **2%** → pas d’alerte.

# Modèle Kp ≥ 4 dans les 48 h

Entraîné le 2026-12-10 09:11 UTC. Seuil d'alerte (choisi sur la validation) : **0.24**. Modèle en service appris sur 49435 tranches (jusqu'au 2026-12-08).

| Période | Méthode | ROC AUC | PR AUC | Brier | Précision | Rappel | F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | modele | 0.692 | 0.656 | 0.220 | 0.497 | 0.804 | 0.615 |
| validation | persistance | 0.610 | 0.503 | 0.360 | 0.615 | 0.408 | 0.491 |
| validation | climatologie | 0.551 | 0.470 | 0.266 | 0.427 | 0.836 | 0.565 |
| test | modele | 0.754 | 0.744 | 0.205 | 0.536 | 0.892 | 0.669 |
| test | persistance | 0.626 | 0.547 | 0.360 | 0.653 | 0.456 | 0.537 |
| test | climatologie | 0.537 | 0.479 | 0.282 | 0.470 | 0.871 | 0.611 |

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

Dernière tranche (2026-12-10 00:00 UTC) : probabilité **11%** → pas d’alerte.
