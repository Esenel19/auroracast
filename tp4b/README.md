# TP4B AuroraCast : audit, reproductibilité, incidents, restauration (étape 12)

Adaptation d'`audit_cloud.py` (ORION) au projet personnel. `tp4a/train_v1.py` n'est **pas modifié** :
`train_cloud.py` ajoute les 3 règles métier puis l'appelle tel quel.

| Fichier | Rôle |
| --- | --- |
| `train_cloud.py` | 3 règles métier (fail-fast) sur tout le CSV, puis `train_v1.main()` |
| `audit_cloud.py` | `audit` (10 contrôles, code 2 si l'un est faux), `reproduce`, `incident`, `restore` |
| `lancer.sh` | toute la séquence de l'énoncé, dans Cloud Shell : `bash tp4b/lancer.sh` (~ 5 min) |

## Les 3 règles métier

| Règle | Données | Violation signifie | Conséquence |
| --- | --- | --- | --- |
| R1 cohérence du Kp : `kp <= kp_max_24h`, `kp_mean_24h <= kp_max_24h` | `kp`, `kp_mean_24h`, `kp_max_24h` | valeur corrompue, colonnes interverties, fenêtre décalée (une valeur dans [0, 9] peut être impossible) | refus, code 1, aucun fichier |
| R2 disponibilité : cible à H connue seulement si `issued_at + H <= extrait_le` | `issued_at`, 3 cibles, provenance | donnée venue du futur, horloge fausse, fichier retouché | refus, code 1, aucun fichier |
| R3 cibles emboîtées : 6 h = 1 ⇒ 24 h = 1 ⇒ 48 h = 1 | 3 cibles | mauvais horizon, cibles recalculées à part | refus, code 1, aucun fichier |

## Contrôles de l'audit (et ce qu'ils ne prouvent pas)

Voir `NE_PROUVE_PAS` dans `audit_cloud.py`, recopié dans chaque rapport JSON. Par rapport à ORION :
pas de MAE mais PR AUC, Brier, log-loss ; les **périodes** sont vérifiées avec la zone d'exclusion
(pas seulement la présence d'une date de coupure) ; le **test final doit être resté intact** ; le
modèle doit battre la fréquence historique ; les 3 règles métier sont relancées sur le CSV audité.
