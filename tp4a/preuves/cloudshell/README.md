# Exécution réelle dans Azure Cloud Shell (étapes 8 et 10)

**Date** : 08/12/2026 — export à 15:18 UTC, entraînement à 15:19 UTC.
**Environnement** : Azure Cloud Shell (Bash), session éphémère sans stockage persistant, donc **0 €**. Python 3.12.16, machine `Linux-6.1.158.2-microsoft-standard-x86_64`. Aucune ressource Azure n'a été créée.
**Code** : dépôt cloné dans Cloud Shell, commit `c0129c0`.

## Ce qui a réellement été exécuté

```bash
cd ~/auroracast && git pull
python3 -m pip install --user --quiet "psycopg[binary]"
python3 tp4a/export_dataset.py --coupure 2026-12-08 --saisir     # adresse Neon en saisie masquée
python3 tp4a/export_dataset.py --verifier
python3 -m py_compile tp4a/train_v1.py
python3 tp4a/train_v1.py tp4a/data/auroracast_kp.csv
sha256sum tp4a/data/auroracast_kp.csv outputs/model.json outputs/metrics.json
```

| Composant | Rôle | Réellement utilisé ici ? |
| --- | --- | --- |
| Entrepôt PostgreSQL Neon | source de la vue `v_training_kp` | oui, en lecture seule |
| Azure Cloud Shell (Bash) | export, contrôles, entraînement V1 | **oui** |
| Container Apps Jobs, Blob, Key Vault, Log Analytics | chaîne planifiée du projet (TP3) | non sollicités par ce calcul |

## Empreintes (identiques dans Cloud Shell et après téléchargement)

| Fichier | SHA-256 |
| --- | --- |
| `tp4a/data/auroracast_kp.csv` (6,6 Mo, 49 450 lignes) | `9cdbdb3b9e80f3baceb3d20a82de807bcced4195d6b15afa9127b0e19cdaf6c8` |
| `outputs/model.json` → [`model.json`](model.json) | `18a4109ddd98b886578d22141a7632f2da01133840f1ab4e1222ab342cb0c597` |
| `outputs/metrics.json` → [`metrics.json`](metrics.json) | `6cc82f26ce07c214088462b0b86c48072b4ae32b23aac538f484e0192fd3bd6d` |

## Étape 8 : le jeu de données

- Les **10 contrôles bloquants** passent, y compris la version de la vue. Le premier essai avait été **refusé à juste titre** : la base portait encore l'ancienne vue, avec les fenêtres comptées en lignes. Elle a été rechargée par le workflow GitHub « Transformation des données », lancé à la main sur `main`.
- **La correction E est visible dans les données** : les cibles inconnues passent de 0 à 2 à 6 h, de 5 à 13 à 24 h et de 13 à 29 à 48 h. Ce sont les tranches dont la fenêtre touche le trou de novembre, qui sont maintenant vides au lieu d'être calculées par-dessus le trou.
- Trou de la série : 1 trou (30 tranches, du 05/11 au 08/11, voir l'étape 5). Valeurs manquantes : environ 1 % pour le vent solaire, 266 pour `f107`.
- Part de positifs : 9,7 % à 6 h, 21,3 % à 24 h, 32,2 % à 48 h.

## Étape 10 : entraînement V1, horizon 24 h

Apprentissage : 35 056 tranches (2010 → 30/12/2021, zone d'exclusion de 24 h). Validation : 5 832 tranches (2022-2023). Le test 2024+ **n'a pas été évalué**.

| Validation 2022-2023 | PR AUC | Brier | F1 | Balanced accuracy |
| --- | --- | --- | --- | --- |
| **V1 (logistique, Python seul), seuil 0,24** | **0,598** | **0,163** | **0,567** | **0,700** |
| Fréquence historique (17,5 %) | 0,280 | 0,213 | 0 | 0,500 |
| Climatologie mensuelle | 0,315 | 0,212 | 0,391 | 0,532 |
| Persistance (Kp ≥ 4 dans les 24 dernières heures) | — | — | 0,484 | 0,642 |
| Règle simple (Kp ≥ 3 et Bz vers le sud) | — | — | 0,443 | 0,628 |
| Classe majoritaire (jamais d'alerte) | — | — | 0 | 0,500 |

**Lecture**
- V1 bat **toutes** les références. Sa PR AUC fait plus du double de celle de la fréquence historique, et son F1 dépasse de 0,08 celui de la persistance, la référence la plus exigeante.
- Au seuil de 0,24, V1 détecte **66 %** des tranches à Kp ≥ 4 (rappel), et **49 %** de ses alertes sont suivies d'un Kp ≥ 4 (précision).
- La part de positifs passe de **17,5 %** à l'apprentissage à **28,0 %** à la validation (cycle solaire 25 plus actif). Les probabilités apprises sur 2010-2021 sont donc probablement trop basses en 2022-2023 : la calibration sera traitée à l'étape 16 (problème D).
- **Convergence** : le coût passe de 0,599 à 0,355 et la norme du gradient de 0,47 à 0,00039. L'arrêt est dû au **nombre maximal d'itérations** (400), et non à la tolérance (1e-5) : la descente n'est pas totalement terminée. C'est l'objet de l'expérience A de l'étape 11 (taux d'apprentissage).

**Poids** (variables centrées-réduites, donc comparables entre elles ; un poids n'est pas une causalité) :
- constante w0 : −1,97 ;
- poids positifs : `bt_mean_3h` +0,45, `kp` +0,44, `density_mean_6h` +0,38, `kp_mean_24h` +0,29, `kp_max_24h_27d` +0,23 (rotation solaire), `speed_mean_6h` +0,21 ;
- poids négatif : `bz_mean_3h` −0,20. Un Bz orienté au sud, donc négatif, augmente le potentiel.
- `kp_max_24h` (−0,03) et `bz_min_6h` (+0,01) pèsent peu : ils sont très corrélés à `kp_mean_24h` et à `bz_mean_3h`.

## Limites

- SHA-256 prouve l'**identité** des fichiers, pas l'exactitude des données.
- Historique en Kp définitif et en vent solaire OMNI, contre Kp NOAA et vent RTSW en temps réel (écart mesuré : [docs/disponibilite_variables.md](../../../docs/disponibilite_variables.md)).
- La cible est un **potentiel** géomagnétique : aucune donnée n'indique si une aurore a été vue.
