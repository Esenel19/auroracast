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
