## Tables propres (météo de l'espace)

| Table | Lignes | Début | Fin | Périodes manquantes | Sources |
| --- | --- | --- | --- | --- | --- |
| kp_3h | 277572 | 1932-01-01T00:00:00+00:00 | 2027-01-02T03:00:00+00:00 | 30 | gfz 277064, noaa 508 |
| solar_daily | 34633 | 1932-01-01T00:00:00+00:00 | 2026-10-26T00:00:00+00:00 | 0 | gfz 34633 |
| solar_wind_hourly | 149047 | 2010-01-01T00:00:00+00:00 | 2027-01-02T06:00:00+00:00 | 0 | omni 146493, noaa_rtsw 1376, absent 1157, interpolated 21 |
| kp_forecast | 719 | 2026-10-26T19:45:15+00:00 | 2027-01-02T06:23:33+00:00 | — |  |

Plus longs trous du vent solaire :

- 2026-10-13T01:00:00+00:00 → 2026-10-26T15:00:00+00:00 (327 h)
- 2026-11-05T07:00:00+00:00 → 2026-11-15T05:00:00+00:00 (239 h)
- 2026-07-24T17:00:00+00:00 → 2026-07-26T15:00:00+00:00 (47 h)
- 2026-08-03T03:00:00+00:00 → 2026-08-04T20:00:00+00:00 (42 h)
- 2021-06-26T17:00:00+00:00 → 2021-06-27T20:00:00+00:00 (28 h)

## Nébulosité observée (NOAA GHCNh)

| Lieu | Station | Début | Fin | Heures avec nuages | Ciel dégagé (0-2 octas) | Ciel invisible (h) |
| --- | --- | --- | --- | --- | --- | --- |
| kiruna | SWI0000ESNQ | 2010-01-01 | 2026-12-30 | 88% | 33% | 5090 |
| rovaniemi | FIM00002847 | 2010-01-01 | 2026-12-30 | 82% | 32% | 2110 |
| tromso | NOM00001026 | 2010-01-01 | 2026-12-30 | 31% | 32% | 1387 |

## Météo quotidienne observée (NOAA GSOD, requêtes SQL BigQuery)

| Lieu | Station | Début | Fin | Jours manquants | Visibilité absente | Précipitations absentes | Jours de brouillard |
| --- | --- | --- | --- | --- | --- | --- | --- |
| kiruna | KIRUNA | 2010-01-01 | 2025-08-24 | 24 | 0.4% | 100.0% | 569 |
| rovaniemi | ROVANIEMI RAUTATIEASEMA | 2010-01-01 | 2025-08-24 | 111 | 3.4% | 99.6% | 493 |
| tromso | TROMSO | 2010-01-01 | 2025-08-24 | 178 | 4.1% | 7.7% | 155 |

Valeurs hors bornes écartées : aucune ; jours min/moy/max incohérents : 0.

## Météo horaire observée (NOAA GHCNh)

| Lieu | Station | Début | Fin | Température | Visibilité | Heures de brouillard | Valeurs écartées (qualité) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| kiruna | SWI0000ESNQ | 2010-01-01 | 2026-12-30 | 99% | 96% | 966 | 219 |
| rovaniemi | FIM00002847 | 2010-01-01 | 2026-12-30 | 95% | 86% | 941 | 32 |
| tromso | NOM00001026 | 2010-01-01 | 2026-12-30 | 99% | 31% | 366 | 0 |

Contrôle croisé GHCNh → GSOD (température moyenne du jour, jours avec au moins 18 heures de température) :

| Lieu | Jours comparés | Écart moyen (°C) | Jours à ±0,5 °C | Accord jours de brouillard |
| --- | --- | --- | --- | --- |
| kiruna | 5663 | 0.086 | 99.7% | 95.3% |
| rovaniemi | 5287 | 0.026 | 99.8% | 98.6% |
| tromso | 5533 | 0.04 | 99.3% | 99.8% |

## Prévisions météo (MET Norway)

| Lieu | Prévisions collectées | Dernière émission | Pas horaires | Jusqu'au | Pas avec brouillard |
| --- | --- | --- | --- | --- | --- |
| kiruna | 142 | 2027-01-02T05:27 | 54 | 2027-01-11T18:00 | 55 |
| rovaniemi | 143 | 2027-01-02T05:27 | 54 | 2027-01-11T18:00 | 55 |
| tromso | 143 | 2027-01-02T05:27 | 54 | 2027-01-11T18:00 | 55 |

## Table astronomique (calcul local, PyEphem 4.2.1)

| Lieu | Début | Fin | Heures de nuit noire (Soleil < -18°) | Jours de nuit polaire | Jours de soleil de minuit |
| --- | --- | --- | --- | --- | --- |
| kiruna | 2010-01-01 | 2027-01-12 | 22% | 371 | 853 |
| rovaniemi | 2010-01-01 | 2027-01-12 | 22% | 0 | 508 |
| tromso | 2010-01-01 | 2027-01-12 | 21% | 837 | 1168 |
