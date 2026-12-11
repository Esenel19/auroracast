# Retour de Jérémie sur le TP3 : fiche de suivi

Retour reçu le 08/12/2026 sur la version du TP3 du **17/11** (avant le déploiement réel du 20/11).
Problématique individuelle fixée : **produire des prévisions probabilistes fiables d'événements
géomagnétiques à plusieurs horizons, en garantissant la disponibilité temporelle des données et la
calibration des probabilités.**

Légende : ✅ déjà fait (à lui montrer) · 🔧 à adapter · ⬜ à faire · ⚠️ problème à corriger chez nous

## 1. Ce qui est déjà fait depuis sa lecture (à lui transmettre)

| § | Demande | État |
| --- | --- | --- |
| 4 | Séparer les droits par conteneur (lecture du brut, écriture du préparé, des modèles, des rapports) | ✅ 5 identités, une par usage, droits conteneur par conteneur (`azure/main.bicep`) |
| 5 | OIDC limité au dépôt et à la branche ; secret Neon distinct | ✅ fédération limitée à `main` ; l'identité GitHub n'a aucun accès aux données ni aux secrets ; Neon seulement dans Key Vault |
| 7 | Corriger C4 (`timeout-minutes`) | ✅ corrigé dans `ci.yml` (15 min) ; ✅ le contrôle vérifie désormais **chaque job** (étape 1) |
| 2-3 | Provisionnement réel | ✅ fait le 20/11, avec P5 et P6 ; ⬜ captures P1 à P4 à joindre |
| 11, 16 | Métriques adaptées aux événements rares | ✅ PR AUC, Brier, F1, balanced accuracy, log-loss (étape 9), diagrammes de fiabilité et ECE (étapes 16-17) ; ⬜ **courbes PR** non tracées |

## 2. Problèmes de méthode à corriger chez nous

| | Problème | Correction prévue | État |
| --- | --- | --- | --- |
| ⚠️ A | **Pas de zone d'exclusion entre les périodes** (§ 18) : en fin 2021, une tranche d'apprentissage a sa cible (6, 24 ou 48 h) dans la validation 2022. Idem entre validation et test. | Retirer les h dernières heures avant chaque coupure (`split`), comme le fait déjà la validation glissante. | ✅ corrigé (étape 7 : zone d'exclusion dans `split`, `train_v1`, validation glissante) |
| ⚠️ B | **Le test a servi à une décision** (§ 24) : la forêt a été refusée à 6 h parce qu'elle perdait sur le test 2024+. Ce test n'est donc plus « final ». | Prendre toutes les décisions sur la validation glissante, et garder un test final jamais regardé (à définir ensemble, par exemple la dernière année). | ✅ protocole corrigé (étape 17 : décision figée avant la lecture unique du test) ; limite : test déjà vu en novembre, seul un test prospectif est vierge |
| ⚠️ C | **Disponibilité réelle des données** (§ 18) : l'entraînement utilise le Kp **définitif** du GFZ et le vent solaire **OMNI** retraité, publiés avec retard, alors qu'en temps réel on n'a que le Kp provisoire NOAA et le vent RTSW. | Tableau de disponibilité des 12 variables, puis mesure de l'écart. | 🔧 en partie (étape 7 : disponibilité des 12 variables, écart Kp NOAA / GFZ mesuré) ; ⬜ écart OMNI / RTSW non mesuré, ⬜ collecte GFZ non planifiée (`f107` absent depuis le 31/10) |
| ⚠️ D | **Calibration non vérifiée** (§ 23) : la forêt aléatoire, en production à 24 et 48 h, a des probabilités souvent mal calibrées. | Courbes de calibration et calibration sigmoïde ou isotone, sur une période distincte. | ✅ traité (étape 16 : la forêt est calibrée, l'écart 2022-2023 est une dérive ; alerte de dérive en production à l'étape 18) |
| ⚠️ E | **Fenêtres de la vue comptées en lignes** (trouvé à l'étape 5) : quand des tranches de Kp manquent, « les 2, 8 ou 16 tranches suivantes » sautent par-dessus le trou. Lors de la coupure de novembre, 26 cibles portaient sur 96 à 138 h au lieu de 6, 24 ou 48 h. | Fenêtres en heures ou grille continue, cible vide si une tranche manque (étape 7). | ✅ corrigé (étape 7 : fenêtres de la vue en heures) |

## 3. Plan pas à pas

| Étape | TP | Contenu | § | État |
| --- | --- | --- | --- | --- |
| 1 | TP3 | Contrôle C4 job par job, tests de non-régression (le contrôle détecte toujours un job sans limite), rapports avant / après | 7 | ✅ |
| 2 | TP3 | Recherche de secrets dans **tout l'historique Git** ; vérifier que les journaux et artefacts n'exposent rien | 8 | ✅ |
| 3 | TP3 | Script de déploiement : vérifier abonnement, groupe, région autorisée, crédit et droits **avant** toute création ; « OUI » ne suffit plus seul | 9 | ✅ |
| 4 | TP3 | Justifier Container Apps Jobs face à GitHub Actions (isolation, identités, traçabilité, séparation CI/CD et entraînement) | 3 | ✅ |
| 5 | TP3 | Analyse de l'interruption du 05/11 06:50 au 16/11 06:33 UTC : sources touchées, données récupérables, effet sur les variables et les horizons | 10 | ✅ |
| 6 | TP4A | Fiche scientifique des 3 modèles : instant de référence, fenêtre future (« au moins une fois », et non un instant précis), classes, variables, préparation, périodes, hyperparamètres | 1, 11, 17 | ✅ |
| 7 | TP4A | Tableau de disponibilité temporelle des 12 variables + zone d'exclusion (corrige A et C) | 18 | ✅ |
| 8 | TP4A | Export du jeu de données réel (vue `v_training_kp`) en CSV, avec provenance et SHA-256 | énoncé § 4 | ✅ |
| 9 | TP4A | `train_v1.py` autonome (Python seul, sans bibliothèque) : régression logistique par descente de gradient, séparation chronologique avec zone d'exclusion, probabilités, seuil choisi sur la validation, baselines (classe majoritaire, fréquence historique, persistance, règle simple), métriques des événements rares, `model.json` et `metrics.json` | 13, 15, 16 ; énoncé § 5-6 | ✅ |
| 10 | TP4A | Exécution réelle dans **Azure Cloud Shell** (session éphémère, 0 €), preuves et empreintes | énoncé § 3, 5 | ✅ |
| 11 | TP4A | 4 expériences adaptées : taux d'apprentissage, retrait d'une variable à risque de fuite, donnée invalide rejetée, autre baseline ; bilan | énoncé § 7 | ✅ |
| 12 | TP4B | `audit_cloud.py` adapté (audit, reproduce, incident, restore), 3 règles de validation métier, audit qui sait échouer | énoncé TP4B ; 19 | ✅ |
| 13 | TP4B | Les 9 scénarios d'incident de Jérémie (doublon, date incohérente, variable manquante, valeur non finie, coupure de collecte, donnée future, mauvais horizon, modification valide, changement de seuil) | 19 | ✅ |
| 14 | TP5A | Mathématiques de la régression logistique : sigmoïde, entropie croisée, gradient, L2, pondération des classes | 20 ; énoncé TP5A | ✅ |
| 15 | TP5B | Instrumenter la régression logistique de `train_v1.py` (coût, norme du gradient, coefficients, arrêt), la comparer à scikit-learn | 21 ; énoncé TP5B | ✅ |
| 16 | TP6 | Candidats V1, V2-A à V2-D ; calibration sur données distinctes (corrige D) | 22, 23 | ✅ |
| 17 | TP7 | Matrice comparative 3 horizons × modèles, seuils de décision par horizon, test final intact (corrige B) | 14, 24 | ✅ |
| 18 | TP8 | États de fraîcheur DATA_OK, DATA_STALE, DATA_INCOMPLETE, PREDICTION_UNAVAILABLE ; API par horizon (probabilité, seuil, classe, version, fraîcheur, avertissements) ; un modèle absent ne bloque pas les autres | 25, 26 | ✅ |
| 19 | TP9 | Démonstration complète (prévisions, calibration, seuil, coupure de collecte, données périmées, restauration d'un modèle, nettoyage) | 27 | ✅ |

## 4. Réponses et décisions (08/12/2026)

1. **Individualisation (§ 12)** : projet **entièrement individuel**, aucune brique partagée avec qui
   que ce soit. Collecte, transformations, stockage, variables, entraînement, validation,
   application et déploiement sont réalisés seule. Les mentions « B4 », « B5 » et « partagé » du
   prévol viennent du gabarit du TP et seront retirées.
2. **Énoncés reçus** : TP4A et TP4B (ORION, version 3). Les deux demandent une exécution réelle dans
   **Azure Cloud Shell**, sans ressource payante, avec des scripts Python autonomes, des artefacts
   JSON, des empreintes SHA-256 et des expériences guidées. Pour un projet personnel, ils demandent
   d'adapter la cible, les validations et la méthode : ici, une **classification** par régression
   logistique au lieu de la régression linéaire et de la MAE d'ORION.
3. **Test final (B)** : on garde **2024 → aujourd'hui** comme test final pour le moment. Toutes les
   décisions (variables, réglages, seuils, calibration) seront refaites sans le regarder.

4. **Pas de vérité terrain sur les aurores** (vu avec Jérémie) : aucune donnée n'indique si une
   aurore a réellement été vue. Le projet prédit donc un **potentiel** : l'événement est « Kp ≥ 4
   au moins une fois dans la fenêtre » (activité géomagnétique suffisante), et l'application y
   ajoute des **conditions favorables** (nuit noire, ciel dégagé). Aucune métrique ne mesure des
   aurores observées. Les textes du projet doivent parler de potentiel ou de conditions favorables,
   jamais d'aurore vue ou garantie (repris à l'étape 6 dans la fiche scientifique et l'application).

Énoncés TP5A à TP9 : à transmettre quand ils seront disponibles.

## 5. Avancement

| Étape | Date | Résultat | Preuves |
| --- | --- | --- | --- |
| 1 | 08/12 | C4 réécrit job par job ; un vrai défaut trouvé et corrigé (`transform.yml / application` sans limite) ; 10 tests de non-régression | `azure/preuves/c4/` |
| 2 | 08/12 | C15 : secrets dans tout l'historique (251 commits, 6 branches : 0 secret) ; C16 : journaux et artefacts des workflows ; 6 tests de non-régression | `azure/preuves/secrets/` |
| 3 | 08/12 | Script de déploiement : 9 garde-fous GO/NO-GO (`garde_fous.py`) avant toute création, garde-fous financiers (`gardefous.bicep`) déployés et vérifiés avant le calcul, confirmation liée à l'abonnement ; C13 vérifie l'ordre ; 25 tests ; **simulation réelle dans Cloud Shell : G1 à G8 au vert, décision GO** (G9 attendu en échec avant les garde-fous financiers) | `azure/preuves/deploiement/` |
| 4 | 08/12 | Comparaison mesurée des deux chaînes en parallèle : collectes GitHub 39/136 (29 %, 3 trous > 20 h) contre Azure 136/136 (100 %, retard médian 1 min) ; 6 critères + inconvénients d'Azure ; recommandation : GitHub pour la CI/CD, Azure pour l'exécution planifiée | `azure/preuves/comparaison/` |
| 5 | 08/12 | Coupure du 05/11 au 16/11 mesurée avec le code de transformation réel : 239 h de vent solaire perdues (non récupérables en temps réel), 30 tranches de Kp absentes (récupérables : fichier journalier NOAA déjà archivé, GFZ), prévisions MET Norway et Kp NOAA perdues ; 78-79 tranches sur 88 sans variables de vent ; épisode Kp 5,33 du 07/11 absent ; **26 cibles hors horizon (problème E)** ; `f107` vide depuis le 31/10 (GFZ non planifié) | `azure/preuves/coupure/` |
| 6 | 08/12 | Fiche scientifique des 3 modèles : instant de référence (fin de tranche), fenêtre « au moins une fois », classes et part de positifs par période, 12 variables avec fenêtres et sources, préparation, périodes, hyperparamètres, seuils, comparaison aux références ; problèmes A à E rattachés à leurs étapes ; textes de l'application reformulés (conditions favorables / incertaines / défavorables, potentiel d'aurore) | `docs/fiche_scientifique.md`, `web/`, `src/auroracast/app/` |
| 7 | 08/12 | Délais de publication mesurés (Kp NOAA 10 min, RTSW 5 min, Kp GFZ définitif 38 jours, OMNI au moins 14 jours) ; tableau de disponibilité des 12 variables ; écart Kp NOAA / GFZ définitif +0,21 (écart absolu 0,30, accord Kp ≥ 4 : 6 sur 7) ; **A corrigé** (zone d'exclusion dans `split`), **E corrigé** (fenêtres de la vue en heures), F10.7 décalé d'un jour, heures sans vent solaire marquées `absent` ; reste : écart OMNI / RTSW (OMNI injoignable) et tâche GFZ planifiée | `docs/disponibilite_variables.md`, `docs/disponibilite/` |
| 8 | 08/12 | Script d'export du jeu réel : coupure fixe, adresse Neon en saisie masquée, 10 contrôles bloquants (dont la version de la vue), provenance et SHA-256, `--verifier` ; premier essai refusé à juste titre (vue encore ancienne dans Neon) ; **export réussi dans Cloud Shell** après rechargement de Neon : 49 450 lignes, 10 contrôles au vert, SHA-256 `9cdbdb3b…` identique après téléchargement ; correction E visible (cibles inconnues de 0 à 2 à 6 h) | `tp4a/data/`, `tp4a/export_dataset.py` |
| 9 | 08/12 | `train_v1.py` en Python seul : contrôles ligne par ligne, zone d'exclusion, médiane et centrage-réduction appris sur l'apprentissage, logistique par descente de gradient (historique de convergence), seuil sur la validation, 5 références, PR AUC / Brier / log-loss / F1 / balanced accuracy, test final seulement avec `--test` ; mêmes poids et mêmes métriques que scikit-learn (14 tests) | `tp4a/train_v1.py` |
| 10 | 08/12 | **Entraînement réel dans Azure Cloud Shell** (session éphémère, 0 €, Python 3.12) : V1 à 24 h sur la validation 2022-2023 : PR AUC 0,598 contre 0,280 (fréquence historique), Brier 0,163 contre 0,213, F1 0,567 contre 0,484 (persistance) ; 400 itérations sans atteindre la tolérance ; 3 empreintes identiques Cloud Shell / PC. Question ouverte : la tâche Azure `transform` n'a pas rechargé la base interrogée (dernier chargement 10:59, workflow GitHub) → vérifier dans quelle base elle écrit | `tp4a/preuves/cloudshell/` |
| incident | 10/12 | **INC-014, nuit du 09 au 10/12** : transformation et entraînement GitHub en échec depuis 19:25 UTC. Cause : scikit-learn 1.10.0 (sorti le 09/12 à 17:57), installé automatiquement par GitHub (version non figée) ; paramètre `penalty` supprimé (`KeyError`) et forêts enregistrées en 1.9.1 illisibles. Azure **non touché** (image figée en 1.9.1). Correction : `scikit-learn==1.9.1` figé (mêmes versions GitHub / Azure), code compatible 1.10, `ruff` figé ; CI rouge depuis le 08/12 (nouvelles règles ruff) également corrigée. Preuve de reproductibilité pour la comparaison : la chaîne non figée casse sans changement de code | `requirements.txt`, `src/auroracast/model/train.py` |
| 11 | 10/12 | **4 expériences dans Cloud Shell** (`lancer.sh`, `train_v1.py` intact, empreinte identique avant et après) : A taux 0,05 / 0,5 / 5 → 0,05 ne converge pas (gradient 0,021), 5 oscille (PR AUC 0,49) ; B sans `f107` → perte < 0,001 (argument pour la retirer) ; C Kp = −3 refusé ligne 2, aucun fichier écrit, restauration OK ; D « fréquence sachant le Kp actuel » → PR AUC 0,51 : la persistance porte l'essentiel du signal, V1 (0,60) la bat. Nouvelle référence à battre | `tp4a/preuves/experiences/README.md` |
| 12 | 10/12 | **TP4B dans Cloud Shell** (prévol GO, 0 €, aucune ressource) : `train_cloud.py` = 3 règles métier (R1 cohérence du Kp, R2 disponibilité temporelle, R3 cibles emboîtées) puis `train_v1.py` intact ; audit 10/10 vrais (code 0), reproduction identique (`model.json` = même SHA qu'à l'étape 10), 3 incidents refusés (code 1) avec un test qui réussit (code 0), source inchangée, restauration identique, audit sur CSV modifié en échec (code 2) | `tp4b/preuves/README.md` |
| 13 | 11/12 | **9 scénarios d'incident dans Cloud Shell, 9/9 conformes** (attendu écrit avant) : 4 refus techniques (doublon, date, colonne, `nan`), donnée future refusée (R2), **mauvais horizon refusé par la nouvelle règle R4** (cibles recalculées depuis le Kp : 148 324 sur 148 324 retrouvées), coupure acceptée avec avertissement (trou non déclaré), modification valide journalisée, seuil modifié à la main refusé par l'audit (rappel 66 % → 33 % à PR AUC égale) | `tp4b/preuves/scenarios/README.md` |
| 14 | 11/12 | **TP5A en local** (énoncé reçu le 11/12) : exercices 03 à 07 calculés et vérifiés à 1e-6 (`tp5a/analyse_cout.py`, 8 tests), Q1 à Q15 ; application à V1 : coût réellement optimisé = entropie croisée + 0,001/2 Σw² (`train_v1.py` l. 196), recalculé à 0,355425 = historique ; gradient analytique = différences finies (écart 1e-12) ; plus fortes pertes = événements réels (fin de tempête du 24/04/2023, débuts soudains de 2022). Conclusion personnelle laissée à l'étudiante | `tp5a/rapport.md` |
| 15 | 11/12 | **TP5B en local** : `gradient_descent.py` (5 taux, arrêt CONVERGE / LIMITE / NON_FINI, 1,1 diverge en restant fini → LIMITE), `regression.py` (droite apprise w = 2, b = 1, différences finies à 5e-11), 13 tests, 6 graphiques ; V1 : itération 1 recalculée (0,599171 = historique), taux 5 bloqué à 0,4295 avec gradient 0,25 (coût fini ≠ convergence) ; lbfgs et forêts expliqués. **L'énoncé TP5B indique que le module ORION s'arrête là (aucun TP6 demandé)** : étapes 16 à 19 à confirmer avec Jérémie | `tp5b/rapport.md` |
| 16 | 11/12 | **Candidats et calibration en local** (test 2024+ jamais chargé) : V1, V2-A sans f107, V2-B pondéré, V2-C forêt de production, V2-D gradient boosting, à 6, 24 et 48 h ; calibrateurs sigmoïde et isotone. **Calibrer sur 2020-2021 dégrade** 24 et 48 h (minimum solaire : 11,9 % de positifs contre 28 % en 2022-2023) ; calibré hors échantillon sur 2010-2021, aucun gain. **D : la forêt n'est pas mal calibrée** (ECE hors échantillon 0,013 à 24 h) ; l'écart en 2022-2023 est une **dérive** (sous-estimation 24 % contre 28 %), qu'un calibrateur figé ne corrige pas ; la calibration répare V2-B (ECE 0,246 → 0,036). Décision : pas de calibrateur, suivi de fiabilité et alerte de dérive (étape 18). À reprendre à l'étape 17 : la forêt est meilleure aussi à 6 h ; f107 gardée (calibration à 48 h) | `tp6/rapport.md` |
| 17 | 11/12 | **B corrigé (protocole)** : matrice 3 horizons × 5 modèles + 2 références sur validation glissante 2018-2023 (test exclu, vérifié par test) ; règle écrite avant ; **forêt retenue aux 3 horizons** (6/6 années gagnées à 24 et 48 h, ex aequo avec le boosting à 6 h, départagée par le Brier) ; seuils F1 figés 0,31 / 0,26 / 0,30 ; décision committée (46c0f33) **avant** la lecture unique du test, `test_final.py` refuse une décision non committée ou retouchée. Test 2024-2026 : PR AUC 0,72 / 0,72 / 0,74 contre 0,58 / 0,60 / 0,65 pour la meilleure référence, F1 0,64 / 0,65 / 0,67 ; dérive revue en 2025 à 48 h (46 % annoncés, 58 % observés). Le test avait déjà été vu en novembre : seul un test **prospectif** (après le 08/12/2026) est vierge. À valider : forêt à 6 h et seuils figés en production. Fuite mineure trouvée dans `tune.py` (fin 2023) | `tp7/rapport.md` |
| 17 bis | 11/12 | **Décision appliquée en production** (validée par l'étudiante) : `config.json` = forêt aux 3 horizons (6 h : feuilles ≥ 25), `seuil_alerte` figé 0,31 / 0,26 / 0,30 lu par `train.py` (plus recalculé sur 2022-2023 à chaque entraînement ; seuil hors [0,05 ; 0,95] refusé) ; test de cohérence config ↔ `tp7/decision.json` ; répétition locale sur le CSV : contrôle ROC ≥ 0,70 passé aux 3 horizons (0,909 / 0,825 / 0,754) ; fiche scientifique mise à jour | `src/auroracast/model/config.json`, `tests/test_seuil_fige.py` |
| 18 | 11/12 | **États de fraîcheur en production** (`app/freshness.py`) : DATA_OK, DATA_INCOMPLETE (vent solaire remplacé par la médiane), DATA_STALE (> 4 h), PREDICTION_UNAVAILABLE (modèle absent ou illisible, Kp absent, données plus vieilles que l'horizon) ; chargement et prédiction **horizon par horizon** (un modèle cassé, cas INC-014, ne bloque plus les autres) ; `GET /api/previsions[/{h}]` avec probabilité, seuil, classe, version (SHA du modèle), fraîcheur, avertissements, **état recalculé à chaque lecture** ; alerte de dérive sur 90 jours à l'entraînement (aujourd'hui −0,2 / −1,6 / −1,3 pt : pas d'alerte) ; répétition réelle : 8 scénarios conformes, coupure RTSW = 48 h passe de « faible » à « possible » sans signal avant cette étape ; 15 tests | `tp8/rapport.md` |
| 19 | 11/12 | **Démonstration complète** (`tp9/demo.py`, vraie API uvicorn, code de production, CSV réel) : **21/21 conformes** (attendu écrit avant) — prévisions servies (3 × DATA_OK, version et empreinte), calibration (ECE test ≤ 0,05, pas de dérive), seuils = décision figée et retouche détectée, **vraie coupure 05-16/11 rejouée** (indisponible puis incomplet, au lieu de 0,4 / 9 / 21 % affichés en silence), prévision du 08/12 relue aujourd'hui = indisponible, modèle 24 h corrompu puis restauré (même SHA, mêmes probabilités), nettoyage vérifié. Premier essai 20/21 : attendu mal étiqueté (âge des données), corrigé et conservé. **Défaut corrigé** : l'API tombait en 500 sur un fichier de modèle corrompu. Lecture de la production : `tp9/lire_production.sh` (Cloud Shell, GET seulement) | `tp9/README.md` |
| 19 bis | 11/12 | **Production lue dans Cloud Shell** (lecture seule, archive vérifiée `202bc7e8…`) : image d85f27c en service, états de fraîcheur en ligne (3 × DATA_OK, âge 1,8 h), avertissement réel « f107 absent », 5 tâches planifiées toutes `Succeeded`. Les modèles servis datent de l'entraînement de 10:13, **avant** la nouvelle config (6 h encore logistique, seuils recalculés 0,25 / 0,28 / 0,24) : la forêt à 6 h et les seuils figés arriveront avec l'entraînement du 12/12 à 10:13, **à vérifier** en relançant le script | `tp9/preuves/README.md` |
