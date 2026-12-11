# TP4B AuroraCast dans Azure Cloud Shell (étape 12)

**Date** : 10/12/2026, 09:44-09:50 UTC. **Commande unique** : `bash tp4b/lancer.sh` (commit `8517340`).
**Environnement** : Azure Cloud Shell (Bash), Python 3.12.16.

## 1. Prévol sécurité et coût : **GO**

| Point | Constat | Preuve |
| --- | --- | --- |
| Abonnement | « Azure for Students », état `Enabled`, cloud `AzureCloud` | `prevol_compte.json` (aucun identifiant, ni ID d'abonnement, ni locataire, ni e-mail) |
| Compte | type `user` ; rien n'est créé, aucun rôle n'est utilisé au-delà de la lecture du compte | |
| Stockage du shell | `~` sur le disque `overlay` de la session (aucun partage de fichiers monté) : **session éphémère, aucun compte de stockage, 0 €** | `prevol_python.txt` |
| Ressources créées | **aucune** | |
| Secrets | aucun : le calcul lit le CSV figé du dépôt, pas la base Neon | |

Un budget n'empêche pas une dépense, mais ici aucune ressource facturable n'existe : la décision GO
ne repose pas sur une alerte de budget.

## 2. Empreintes de référence

| Fichier | SHA-256 |
| --- | --- |
| `tp4a/data/auroracast_kp.csv` (49 450 lignes) | `9cdbdb3b9e80f3baceb3d20a82de807bcced4195d6b15afa9127b0e19cdaf6c8` |
| `tp4a/train_v1.py` (avant et après : **intact**) | `b06aa6a9bc59091270ca2a73f1a30d600ecdcb43dfb8c42114349822569a142c` |
| `tp4b/train_cloud.py` | `179b51ac6111b801fc3db11d2a334636189f77732704563d2c60869e15793be0` |
| `tp4b/audit_cloud.py` | `04ff655548ff59d76019f8a9b7933b3b87759f463a7b0ad3680b299d8e89aac3` |
| `outputs/model.json` (avant, reproductions, après restauration) | `18a4109ddd98b886578d22141a7632f2da01133840f1ab4e1222ab342cb0c597` |
| `tp4b_preuves.tar.gz` du 10/12 (session expirée avant le téléchargement, non conservée) | `8e318fb2b014340b9c5fc9be9f60d7beb8f2e83c7031ba425f5e3148c133cc35` |
| [`tp4b_preuves.tar.gz`](tp4b_preuves.tar.gz) du 11/12 (relance identique, **archive conservée**, empreinte vérifiée après téléchargement) | `f027a566013712906362c3f3964e09d2fa4963e5df59414158cc6b7b0af1752f` |

**Relance du 11/12 (08:47 UTC, nouvelle session Cloud Shell)** : la session du 10/12 a expiré avant
le téléchargement de l'archive ; `lancer.sh` a donc été relancé tel quel. Mêmes résultats : prévol
GO, audits 10/10 (code 0), 3 incidents refusés, source inchangée, restauration identique, audit en
échec sur CSV modifié (code 2). L'archive diffère (dates d'exécution), pas le calcul.

`model.json` a **la même empreinte qu'à l'étape 10** (08/12) et le 11/12 : trois sessions Cloud Shell
différentes, même CSV, même code, même Python, même résultat à l'octet près.

## 3. Résultats

| Expérience | Attendu | Obtenu |
| --- | --- | --- |
| 5. Audit initial | 10 contrôles vrais, code 0 | **10/10 vrais, code 0** |
| 7.1 Reproduire deux fois | `same_model` et `same_metrics` vrais | **vrais** ; `metrics.json` diffère octet par octet (date, durée, chemin : champs ignorés et déclarés) |
| 7.2 Incident R1 (`kp` = 9,0 > `kp_max_24h` = 0,333) | refus | **refus ligne 2**, code 1, aucun dossier créé |
| 7.2 Incident R2 (cible 48 h remplie avant la fin de sa fenêtre) | refus | **refus ligne 49 451**, code 1, aucun dossier |
| 7.2 Incident R3 (6 h = 1 mais 24 h = 0) | refus | **refus ligne 157**, code 1, aucun dossier |
| Source après les incidents | inchangée | **inchangée** (même SHA-256) |
| 7.3 Variation valide (`f107` 76,9 → 77,0) | empreinte différente, donnée acceptée | `8a70d3b3…7c9e` ≠ source ; **acceptée** par les règles et l'entraînement |
| 7.4 Restauration | artefacts identiques à l'état de départ | **identiques** ; audit final 10/10, code 0 |
| 7.5 Audit sur CSV modifié | échec, code 2 | **`input_sha256_matches` et `input_matches_provenance` faux, code 2** |

## 4. Analyse

**Chaque booléen de l'audit et ce qu'il ne prouve pas** : le rapport JSON l'écrit lui-même
(`ne_prouve_pas`). Contrôle complémentaire proposé pour chaque limite :

| Contrôle | Ne prouve pas | Contrôle complémentaire |
| --- | --- | --- |
| `input_sha256_matches` | que les données sont vraies | comparer un échantillon aux sources (GFZ, NOAA) ; règles métier R1-R3 |
| `input_matches_provenance` | que l'extraction était correcte | les 10 contrôles bloquants de l'export (`export_dataset.py --verifier`) |
| `model_matches_metrics` | que le modèle est bon | `beats_frequency_reference` et la référence « Kp actuel » (étape 11) |
| `metrics_valid` | que les scores sont bons | seuil minimal de PR AUC, fixé AVANT de regarder |
| `temporal_split` | l'absence de fuite par les variables | tableau de disponibilité des 12 variables (étape 8), règle R2 |
| `validation_rows` | un échantillon suffisant pour des événements rares | intervalle de confiance par bootstrap sur la PR AUC (TP7) |
| `convergence` | le meilleur modèle possible | comparaison à scikit-learn (fait dans les tests, TP5B) |
| `test_untouched` | que le test n'a jamais été regardé ailleurs | journal des exécutions avec `--test`, une seule autorisée (TP7) |
| `beats_frequency_reference` | qu'il bat une référence exigeante | battre aussi « fréquence sachant le Kp actuel » (0,506) |
| `business_rules` | que tout est couvert | les 9 scénarios d'incident de l'étape 13 |

**Code retour du test ou du sous-processus ?** L'entraînement lancé sur chaque copie invalide
**échoue** (code 1) : c'est ce qu'on veut. Le test d'incident, lui, **réussit** (code 0) parce que
les 3 échecs attendus ont eu lieu. Confondre les deux ferait croire qu'un pipeline cassé va bien,
ou qu'un rejet réussi est une panne.

**Un audit qui dit toujours OK n'est pas crédible** : 7.5 montre qu'il sait dire non (code 2) dès
qu'un seul octet du CSV change, même pour une modification valide.

**Un hash différent n'est pas forcément une anomalie** (7.3) : la variation de `f107` est valide et
acceptée. L'empreinte dit seulement « ce n'est plus le même fichier ». Il faut donc un **journal des
modifications** : qui, quand, quelle ligne, quelle colonne, ancienne et nouvelle valeur, pourquoi, et
les deux empreintes ; puis un nouvel enregistrement de provenance.

**Reproductible ne veut pas dire bon** : V1 se reproduit à l'octet près, mais la PR AUC de 0,60
reste modeste et une simple table « Kp actuel » atteint déjà 0,51.

**Ce que le hash prouve ou non sur une autre machine** : sous Windows, la même exécution donne
les mêmes nombres, mais un `model.json` d'empreinte différente (`6b5edb7c…`), car Python y écrit les
fins de ligne en CRLF. La reproductibilité à l'octet suppose de figer aussi le système, pas
seulement les données, le code et Python.

## 5. Questions de l'énoncé

- **Un hash identique garantit-il une donnée correcte ?** Non : il garantit l'identité binaire. Un CSV
  faux, mais inchangé, a la même empreinte. La justesse vient des contrôles (export, R1-R3).
- **Pourquoi la reproductibilité ne garantit-elle pas la performance ?** Parce qu'elle mesure la
  stabilité du calcul, pas sa qualité : un modèle médiocre se reproduit aussi bien.
- **Quelles preuves manquent pour un audit réglementaire ?** Signature et horodatage des preuves par
  un tiers, journaux conservés hors de la session (ici, elle s'efface), contrôle d'accès tracé, version
  figée de l'environnement (image), revue indépendante, conservation du test final sous scellé.
- **Conserver l'incident sans exposer de données sensibles ?** Ici, les données sont publiques. En
  général : garder l'empreinte, la ligne, la colonne et le message, plutôt que le fichier complet ;
  sinon, un extrait minimal pseudonymisé. Une seule copie d'incident est gardée (compressée).
- **Code retour du test ou du sous-processus ?** Voir § 4 : le test réussit parce que
  l'entraînement échoue.

## 6. Limites et coût

- 3 règles métier seulement ; les 9 scénarios de Jérémie arrivent à l'étape 13.
- Un seul horizon audité (24 h), une seule coupure ; le test final 2024 → reste non évalué.
- Pas de service d'audit managé : tout tient dans un script et un terminal, et les preuves sont
  téléchargées à la main.
- **Coût : 0 €**, aucune ressource créée. **Décision : GO.**
