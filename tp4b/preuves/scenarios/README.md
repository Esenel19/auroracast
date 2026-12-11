# Les 9 scénarios d'incident dans Azure Cloud Shell (étape 13)

**Date** : 11/12/2026. **Environnement** : Azure Cloud Shell (Bash), Azure for Students, Python 3.12.16,
session éphémère, **0 €**, aucune ressource créée. **Code** : commit `a023e45`.
**Commande unique** : `bash tp4b/lancer_scenarios.sh`. **Résultat : 9/9 conformes, code 0.**

**Principe** : chaque scénario part d'une **copie** du CSV de référence, change **une seule chose**, et
son résultat **attendu est écrit dans le code avant l'exécution** (`tp4b/scenarios.py`). Le script
compare ensuite l'obtenu à l'attendu. La source n'est jamais modifiée (même SHA-256 avant et après).

## Résultats

| # | Scénario | Modification (sur une copie) | Attendu | Obtenu | Code | Détecté par |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | doublon | ligne 102 recopiée juste après elle-même | refus | **refus** | 1 | contrôle technique : « Ligne 103 : doublon de time_utc » |
| 2 | date incohérente | `issued_at` = `time_utc` + 6 h au lieu de + 3 h | refus | **refus** | 1 | contrôle technique : « issued_at doit valoir time_utc + 3 h » |
| 3 | variable manquante | colonne `bz_mean_3h` supprimée | refus | **refus** | 1 | contrôle technique : « Colonnes manquantes » |
| 4 | valeur non finie | `speed_mean_6h` = `nan` | refus | **refus** | 1 | contrôle technique : hors bornes, non fini |
| 5 | coupure de collecte | 4 jours retirés en mars 2015, cibles concernées vidées comme le ferait la vue | accepté avec avertissement | **accepté avec avertissement** | 0 | « trou non déclaré : 32 tranches manquantes » |
| 6 | donnée future | tranche émise le 08/12 à 18:00, après l'extraction de 15:18 | refus | **refus** | 1 | règle métier **R2** |
| 7 | mauvais horizon | colonne 24 h remplacée par la cible à 48 h | refus | **refus** | 1 | règle métier **R4** (R1 à R3 ne le voient pas) |
| 8 | modification valide | `f107` ligne 2 : 76,9 → 77,0 | accepté | **accepté** | 0 | journal de modification écrit |
| 9 | changement de seuil | `seuil_alerte` 0,24 → 0,50 dans `model.json`, sans ré-entraîner | audit en échec | **audit en échec** | 2 | audit : `model_matches_metrics` faux |

## Lecture

**Trois niveaux de défense.** Les contrôles **techniques** (`train_v1.py`) arrêtent ce qui est mal
formé : doublon, date, colonne, valeur non finie. Les règles **métier** (`train_cloud.py`) arrêtent ce
qui est bien formé mais **impossible** : une donnée du futur (R2), une cible d'un autre horizon (R4).
L'**audit** arrête ce qui a été modifié **après** l'entraînement (le seuil).

**Mauvais horizon (7) : pourquoi R4.** Avec la cible 48 h à la place de la 24 h, les cibles restent
0 ou 1, emboîtées (R3) et disponibles à temps (R2) : rien ne cloche en apparence. Seul un recalcul le
voit. R4 recalcule chaque cible depuis la colonne Kp, comme la vue SQL : 1 si un Kp ≥ 4 apparaît
entre t + 3 h et t + H, vide si une tranche manque. Sur le vrai CSV, elle retrouve **exactement les
148 324 cibles vérifiables** (les 26 dernières utilisent un Kp postérieur à la coupure : comptées
comme non vérifiables). Sans R4, le modèle aurait appris un autre problème que celui annoncé.

**Coupure de collecte (5) : accepter, mais le dire.** Un trou est normal dans des données réelles
(celui de novembre 2026 est déclaré dans la provenance). Ce qui ne l'est pas, c'est un trou **non
déclaré** : l'entraînement continue, mais un avertissement est écrit. Effet mesuré : 40 lignes
d'apprentissage en moins à 24 h (35 016 au lieu de 35 056), PR AUC 0,597529 contre 0,597527 :
négligeable ici. Si la coupure n'avait pas vidé les cibles touchées, R4 l'aurait refusée (testé).

**Modification valide (8)** : l'empreinte change (`8a70d3b3…`), la donnée est acceptée, et
`journal_modifications.json` trace l'auteur, la date, la ligne, la colonne, l'ancienne et la nouvelle
valeur, le motif et les deux empreintes. Un hash différent n'est pas une anomalie ; une modification
**non journalisée** en est une.

**Changement de seuil (9) : effet sur la décision.** Mêmes probabilités, donc même PR AUC (0,598) et
même Brier (0,163) : le seuil ne change pas la qualité du modèle, il change **les alertes** :

| Validation 2022-2023, 24 h | Seuil 0,24 (choisi sur la validation) | Seuil 0,50 (modifié à la main) |
| --- | --- | --- |
| Alertes justes (VP) | 1 086 | 542 |
| Fausses alertes (FP) | 1 112 | 218 |
| Épisodes manqués (FN) | 548 | 1 092 |
| Précision | 49 % | 71 % |
| **Rappel** | **66 %** | **33 %** |
| F1 | 0,567 | 0,453 |

Avec 0,50, il y a moins de fausses alertes, mais **deux épisodes de Kp ≥ 4 sur trois sont manqués**.
Changer le seuil est donc une **décision métier**, à documenter et à re-mesurer (nouveau
`metrics.json`), jamais une retouche du fichier. L'audit l'a refusé parce que `model.json` ne
correspondait plus à `metrics.json`. Le choix du seuil par horizon sera repris au TP7.

## Limites

- Un seul exemple par scénario, sur un seul horizon (24 h) ; les scénarios ne couvrent pas tout.
- R4 vérifie les cibles **contre la colonne Kp du même fichier** : si le Kp lui-même est faux mais
  cohérent, rien ne le voit (il faudrait comparer à la source GFZ).
- La coupure est simulée sur les lignes du CSV : les variables glissantes après le trou (moyennes sur
  24 h) n'ont pas été recalculées comme le ferait la vue.

## Fichiers

[`tp4b_scenarios.tar.gz`](tp4b_scenarios.tar.gz), SHA-256 `fd260730b5be2cc886c53745f3a48b86c7e49387d3ec59d44f39a6ca6675deee`
(identique dans Cloud Shell et après téléchargement) : `scenarios.json` et `scenarios.md`, la sortie
complète, le journal de modification, la copie de l'incident 7, les artefacts au seuil modifié, et
les empreintes avant et après (`train_v1.py` intact : `b06aa6a9…`).
