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
| 7 | Corriger C4 (`timeout-minutes`) | ✅ corrigé dans `ci.yml` (15 min) ; 🔧 le contrôle doit vérifier **chaque job**, pas le fichier |
| 2-3 | Provisionnement réel | ✅ fait le 20/11, avec P5 et P6 ; ⬜ captures P1 à P4 à joindre |
| 11, 16 | Métriques adaptées aux événements rares | 🔧 PR AUC, Brier, F1 calculés ; il manque balanced accuracy, log-loss, courbes PR et calibration |

## 2. Problèmes de méthode à corriger chez nous

| | Problème | Correction prévue |
| --- | --- | --- |
| ⚠️ A | **Pas de zone d'exclusion entre les périodes** (§ 18) : en fin 2021, une tranche d'apprentissage a sa cible (6, 24 ou 48 h) dans la validation 2022. Idem entre validation et test. | Retirer les h dernières heures avant chaque coupure (`split`), comme le fait déjà la validation glissante. |
| ⚠️ B | **Le test a servi à une décision** (§ 24) : la forêt a été refusée à 6 h parce qu'elle perdait sur le test 2024+. Ce test n'est donc plus « final ». | Prendre toutes les décisions sur la validation glissante, et garder un test final jamais regardé (à définir ensemble, par exemple la dernière année). |
| ⚠️ C | **Disponibilité réelle des données** (§ 18) : l'entraînement utilise le Kp **définitif** du GFZ et le vent solaire **OMNI** retraité, publiés avec retard, alors qu'en temps réel on n'a que le Kp provisoire NOAA et le vent RTSW. | Tableau de disponibilité des 12 variables, puis mesure de l'écart. |
| ⚠️ D | **Calibration non vérifiée** (§ 23) : la forêt aléatoire, en production à 24 et 48 h, a des probabilités souvent mal calibrées. | Courbes de calibration et calibration sigmoïde ou isotone, sur une période distincte. |

## 3. Plan pas à pas

| Étape | TP | Contenu | § | État |
| --- | --- | --- | --- | --- |
| 1 | TP3 | Contrôle C4 job par job, tests de non-régression (le contrôle détecte toujours un job sans limite), rapports avant / après | 7 | ⬜ |
| 2 | TP3 | Recherche de secrets dans **tout l'historique Git** ; vérifier que les journaux et artefacts n'exposent rien | 8 | ⬜ |
| 3 | TP3 | Script de déploiement : vérifier abonnement, groupe, région autorisée, crédit et droits **avant** toute création ; « OUI » ne suffit plus seul | 9 | ⬜ |
| 4 | TP3 | Justifier Container Apps Jobs face à GitHub Actions (isolation, identités, traçabilité, séparation CI/CD et entraînement) | 3 | ⬜ |
| 5 | TP3 | Analyse de l'interruption du 05/11 06:50 au 16/11 06:33 UTC : sources touchées, données récupérables, effet sur les variables et les horizons | 10 | ⬜ |
| 6 | TP4A | Fiche scientifique des 3 modèles : instant de référence, fenêtre future (« au moins une fois », et non un instant précis), classes, variables, préparation, périodes, hyperparamètres | 1, 11, 17 | ⬜ |
| 7 | TP4A | Tableau de disponibilité temporelle des 12 variables + zone d'exclusion (corrige A et C) | 18 | ⬜ |
| 8 | TP4A | Modèle de référence V1 et baselines (classe majoritaire, fréquence historique, persistance, règle simple) ; toutes les métriques des événements rares ; artefacts + SHA-256 | 13, 15, 16 | ⬜ |
| 9 | TP4B | Audit (intégrité, horizons, ordre des variables, reproductibilité) et 9 scénarios d'incident | 19 | ⬜ |
| 10 | TP5A | Mathématiques de la régression logistique : sigmoïde, entropie croisée, gradient, L2, pondération des classes | 20 | ⬜ |
| 11 | TP5B | Régression logistique écrite à la main par descente de gradient, instrumentée, comparée à scikit-learn | 21 | ⬜ |
| 12 | TP6 | Candidats V1, V2-A à V2-D ; calibration sur données distinctes (corrige D) | 22, 23 | ⬜ |
| 13 | TP7 | Matrice comparative 3 horizons × modèles, seuils de décision par horizon, test final intact (corrige B) | 14, 24 | ⬜ |
| 14 | TP8 | États de fraîcheur DATA_OK, DATA_STALE, DATA_INCOMPLETE, PREDICTION_UNAVAILABLE ; API par horizon (probabilité, seuil, classe, version, fraîcheur, avertissements) ; un modèle absent ne bloque pas les autres | 25, 26 | ⬜ |
| 15 | TP9 | Démonstration complète (prévisions, calibration, seuil, coupure de collecte, données périmées, restauration d'un modèle, nettoyage) | 27 | ⬜ |

## 4. Ce dont on a besoin de toi

1. **Individualisation (§ 12)** : quelles parties as-tu faites seule, et y a-t-il des briques partagées avec d'autres étudiants ? Les mentions « B4 », « B5 » et « partagé » viennent du gabarit du prévol.
2. **Les sujets des TP4A à TP9 (programme ORION)**, s'ils existent sous forme de fichiers, pour coller aux livrables attendus (noms, formats, SHA-256…).
3. **Le test final (B)** : on garde la période actuelle 2024 → aujourd'hui comme test final et on refait les choix sans lui, ou on réserve une nouvelle période ?
