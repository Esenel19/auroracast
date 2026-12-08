# TP4A — jeu de données réel AuroraCast (étape 8)

Le TP4A demande de travailler sur le CSV du projet plutôt que sur `input_demo.csv` (énoncé, § 4). Ce dossier contient l'export de la vue d'entraînement `v_training_kp`, figé à une date de coupure, avec sa provenance et son empreinte.

| Fichier | Contenu |
| --- | --- |
| [`export_dataset.py`](export_dataset.py) | export depuis Neon, contrôles de qualité, provenance ; `--verifier` recontrôle le CSV sans base |
| `data/auroracast_kp.csv` | une ligne par tranche de 3 h depuis 2010 : `time_utc`, `issued_at`, 12 variables, 3 cibles |
| `data/auroracast_kp_provenance.json` | requête, coupure, commit Git, empreinte de la définition de la vue, licences des sources, contrôles, SHA-256 du CSV |

## Colonnes

| Colonne | Unité | Rôle | Disponible à `issued_at` ? |
| --- | --- | --- | --- |
| `time_utc` | ISO 8601, UTC | début de la tranche de 3 h, **clé** (unique) | — |
| `issued_at` | ISO 8601, UTC | émission de la prévision = `time_utc + 3 h` | — |
| `kp`, `kp_mean_24h`, `kp_max_24h`, `kp_max_24h_27d` | indice 0 à 9 | variables Kp | oui (Kp NOAA publié environ 10 min après la fin de la tranche) |
| `bz_mean_3h`, `bz_min_6h`, `bt_mean_3h` | nT | champ magnétique du vent solaire | oui (RTSW, environ 5 min) |
| `speed_mean_6h` / `density_mean_6h` | km/s / particules par cm³ | vitesse et densité du vent solaire | oui |
| `f107` | sfu | flux solaire, valeur de 2 à 5 jours | oui (décalage volontaire) |
| `doy_sin`, `doy_cos` | sans unité | saison | oui (calcul) |
| `aurora_kp4_6h`, `_24h`, `_48h` | 0 ou 1, vide si inconnue | **cibles** : Kp ≥ 4 au moins une fois dans la fenêtre | non : c'est le futur à prévoir |

Détail des délais et de l'écart entre temps réel et historique : [docs/disponibilite_variables.md](../docs/disponibilite_variables.md).

## Contrôles

**Bloquants** (l'export est refusé si l'un échoue, rien n'est écrit) :
- au moins 30 lignes et 10 dates ;
- aucun doublon de `time_utc` ; ordre chronologique ; tranches alignées sur 00, 03, …, 21 h ;
- `issued_at = time_utc + 3 h` ;
- aucune valeur non finie, aucune valeur hors bornes physiques ;
- cibles égales à 0, 1 ou vides ;
- aucune ligne après la coupure ;
- la vue de la base est celle du dépôt (fenêtres en heures, problème E corrigé).

**Mesurés sans bloquer** (car ils décrivent la réalité des sources) : trous de la série, valeurs manquantes par variable, part de positifs par cible.

Tests : `tests/test_tp4a_export.py`. Chaque défaut injecté (doublon, Kp à 12, valeur infinie, cible à 2, `issued_at` faux, ligne après la coupure, fichier modifié après coup) est bien détecté.

## Refaire ou vérifier

```bash
python tp4a/export_dataset.py --coupure 2026-12-08 --saisir   # adresse Neon masquée, jamais écrite
python tp4a/export_dataset.py --verifier               # sans base : SHA-256 et contrôles
sha256sum tp4a/data/auroracast_kp.csv                  # à comparer à la provenance (dans Cloud Shell aussi)
```

Refaire l'export avec la même coupure redonne les mêmes lignes, sauf si une source amont a révisé ses données entre-temps (le Kp provisoire du GFZ devient définitif après environ 38 jours). C'est pour cette raison que l'empreinte de la définition de la vue et le commit Git sont enregistrés.

# Entraînement V1 en Python seul (étape 9)

[`train_v1.py`](train_v1.py) est la version AuroraCast du `train_v1.py` d'ORION. Le script est autonome et n'utilise **que la bibliothèque standard** de Python, sans numpy ni scikit-learn : il tourne tel quel dans Cloud Shell. Différence avec ORION : AuroraCast est une **classification** (Kp ≥ 4 au moins une fois dans la fenêtre, ou non). On utilise donc une régression logistique et l'entropie croisée, au lieu d'une régression linéaire et de la MAE.

## Ce que fait le script

| Étape | AuroraCast V1 | Équivalent ORION |
| --- | --- | --- |
| Contrôles | colonnes, dates ISO alignées sur 3 h, `issued_at = time_utc + 3 h`, doublons, ordre, nombres finis dans les bornes physiques, cible 0, 1 ou vide ; arrêt à la **première ligne invalide**, avec son numéro, sans rien écrire | « Ligne 2 : doublon ou valeur invalide » |
| Séparation | apprentissage < 2022, validation 2022-2023, test ≥ 2024 ; **zone d'exclusion** de H heures avant chaque coupure | 80 % des dates / 20 % |
| Préparation | médiane de l'apprentissage pour les valeurs manquantes, puis centrage-réduction avec la moyenne et l'écart type de l'apprentissage | `price/20`, `stock/200` |
| Prédiction | `p = σ(w0 + w1·z1 + … + w12·z12)`, avec `σ(z) = 1 / (1 + e^-z)` | `w0 + w1·x1 + …` |
| Coût | `J(w) = −moyenne[y·log p + (1−y)·log(1−p)] + L2/2 · Σ w_j²` (sans w0) | erreur quadratique moyenne |
| Gradient | `∂J/∂w_j = moyenne[(p − y)·x_j] + L2·w_j` | `2·erreur·x_j` |
| Mise à jour | `w[j] -= LEARNING_RATE * grad[j]`, 400 itérations sur tout l'apprentissage, arrêt anticipé si la norme du gradient < 1e-5 | `w[j] -= .015 * grad[j]`, 2 400 fois |
| Seuil d'alerte | F1 maximal sur la **validation** | — |
| Références | classe majoritaire, fréquence historique, climatologie mensuelle, persistance (Kp ≥ 4 dans les 24 dernières heures), règle simple (Kp ≥ 3 et Bz vers le sud) | moyenne du train |
| Métriques | PR AUC, ROC AUC, Brier, log-loss, précision, rappel, F1, balanced accuracy, matrice de confusion | MAE |

Le **test final** (2024 →) n'est évalué qu'avec `--test` : on ne le regarde pas pendant les réglages (problème B).

## Lancer

```bash
python3 -m py_compile train_v1.py
python3 train_v1.py auroracast_kp.csv                  # horizon 24 h, environ 40 s
python3 train_v1.py auroracast_kp.csv --horizon 6      # ou 48
cat outputs/metrics.json
cat outputs/model.json
sha256sum auroracast_kp.csv outputs/model.json outputs/metrics.json
```

Options utiles pour les expériences de l'étape 11 : `--taux 0.05` (taux d'apprentissage), `--iterations 1000`, `--l2 0.01`, `--sans kp_max_24h_27d` (retirer une variable), `--out experiences/ref`.

## Sorties

- `outputs/model.json` : variables, constante w0 et poids (sur variables centrées-réduites, donc comparables entre eux), médiane, moyenne et écart type de chaque variable, seuil d'alerte, périodes, zone d'exclusion.
- `outputs/metrics.json` : effectifs, `split_date`, `sha256_input`, réglages, **historique de convergence** (coût et norme du gradient toutes les 50 itérations, cause de l'arrêt), métriques du modèle et des références sur les mêmes tranches, durée, version de Python et machine.

## Vérifié par les tests (`tests/test_tp4a_train_v1.py`)

- La descente de gradient retrouve les poids de `LogisticRegression` de scikit-learn (à 0,001 près), et le coût ne remonte jamais.
- ROC AUC, PR AUC, Brier et log-loss sont identiques à ceux de scikit-learn, ex aequo compris.
- Chaque donnée invalide est refusée avec le numéro de sa ligne, sans écrire de fichier : Kp négatif, vitesse infinie, Bz non numérique, cible à 2, date invalide, `issued_at` faux, doublon.
- La zone d'exclusion est respectée ; `--sans` retire bien la variable ; un taux d'apprentissage absurde est signalé.
