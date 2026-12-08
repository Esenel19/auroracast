# Container Apps Jobs ou GitHub Actions : ce qu'Azure apporte vraiment (retour TP3, § 3)

Demande de Jérémie : le modèle est déjà entraîné dans GitHub Actions ; justifier ce qu'apportent les
Container Apps Jobs (isolation, identités, traçabilité, séparation CI/CD et entraînement, gestion
des ressources, reproductibilité) en le **démontrant**, plutôt que de migrer automatiquement vers une
architecture plus complexe.

Depuis le 20/11/2026, les deux chaînes tournent **en parallèle**, avec le même code et les mêmes
horaires (collecte à hh:17 toutes les 3 h). C'est une comparaison sur les mêmes conditions.

## 1. Mesure : régularité des collectes (21/11 → 07/12/2026)

Mesurée sur les traces de chaque passage avec le même script (`azure/mesure_regularite.py`) : les
commits de la branche `raw-data` pour GitHub, les manifestes du conteneur `raw` pour Azure.

| | GitHub Actions | Container Apps Jobs |
| --- | --- | --- |
| Passages réels / prévus | **39 / 136 (29 %)** | **136 / 136 (100 %)** |
| Retard au créneau (médiane / maximum) | 100 / 179 min | 1 / 4 min |
| Plus long trou entre deux collectes | 26,0 h | 3,1 h |
| Trous de plus de 20 h (perte de vent solaire) | **3** | 0 |

Le flux NOAA du vent solaire ne garde qu'environ 20 h de mesures : chaque trou de plus de 20 h côté
GitHub est une perte définitive. À cela s'ajoute la coupure totale du 05/11 06:50 au 16/11 06:33 UTC
(11 jours), due au blocage de facturation du compte GitHub, et l'incident INC-003 (2 passages sur 13
la première nuit). GitHub documente lui-même que les déclenchements planifiés peuvent être retardés
ou abandonnés en période de forte charge : c'est un service « au mieux », pas une garantie.

Fichiers : `regularite_github.json`, `regularite_azure.json`.

Statut des exécutions Azure de la tâche de collecte (`az containerapp job execution list`, relevé du
08/12) : **100 réussies, 1 en échec**. Azure ne garde que les ~100 dernières exécutions, d'où un total
inférieur aux 136 passages. Une exécution « en échec » n'est pas une collecte perdue : la tâche
signale l'échec dès qu'une source ne répond pas, mais archive quand même tout ce qui a été collecté.
Le manifeste de ce passage figure bien parmi les 136.

## 2. Critère par critère

| Critère de Jérémie | GitHub Actions (planifié) | Container Apps Jobs | Preuve |
| --- | --- | --- | --- |
| **Isolation** | Machine éphémère partagée ; tout workflow de `main` peut lire **tous** les secrets du dépôt | Conteneur éphémère, 1 identité par tâche, aucun secret dans l'image | `azure/main.bicep` (identités), `.dockerignore` |
| **Maîtrise des identités** | Collecte, transformation et entraînement ont `contents: write` : chacun peut réécrire **tout** le dépôt, code compris ; le secret Neon est visible des workflows qui le déclarent | Droits conteneur par conteneur : la collecte écrit seulement `raw`, l'entraînement seulement `models` et `rapports`, l'API lit seulement `site` et `models` ; aucun ne peut toucher au code | `train-model.yml` l. 20-21, `collect-noaa.yml` l. 20-21 ; `main.bicep` (`storageGrants`) |
| **Traçabilité** | Journaux des exécutions publics (dépôt public), conservés 90 jours ; données tracées par commit | Journaux privés (Log Analytics, 30 jours, plafond 0,1 Go/j), historique des exécutions, 2 alertes e-mail ; modèles datés `models/versions/<horodatage>` | `main.bicep` (Log Analytics, alertes) ; INC-007 à INC-012 |
| **Séparation CI/CD et entraînement** | La même plateforme teste le code **et** produit les modèles, avec le droit d'écrire dans le dépôt | GitHub teste, construit et déploie (identité OIDC limitée à `main` : changer l'image, rien d'autre) ; Azure exécute, sans aucun droit sur le dépôt | `azure-deploy.yml` ; rôles Container Apps (Jobs) Contributor seulement |
| **Gestion des ressources** | 4 vCPU / 16 Go imposés ; limites de 10 à 45 min par job | 0,5 à 1 vCPU, 1 à 2 Gio, 900 s, sans relance, choisis par tâche ; API à l'échelle zéro | `main.bicep` (`jobs`) ; prévol C4, C6 |
| **Reproductibilité** | `pip install` à **chaque** exécution, versions non figées : l'environnement peut changer d'un jour à l'autre sans modification du code | Une image construite une fois par commit, testée, étiquetée par le SHA du commit, identique pour l'API et les 5 tâches | `azure-deploy.yml` (`image:${{ github.sha }}`, test de l'image) |
| **Régularité** (ajouté) | 29 % des passages prévus | 100 % | § 1 |

## 3. Ce qu'Azure coûte (à ne pas oublier)

| Inconvénient | Mesure ou fait |
| --- | --- |
| Complexité | 1 modèle Bicep de ~500 lignes, 5 identités, 1 script de déploiement avec 9 garde-fous ; **5 incidents** pendant la mise en place (INC-007 à INC-011) |
| Coût | 0,00 $ en novembre (relevé P2), estimation 1 à 2 $/mois ; GitHub Actions est gratuit pour un dépôt public |
| Durée de vie | Crédit Azure for Students jusqu'au 30/10/2027 ; au-delà, l'abonnement est désactivé |
| Démarrage à froid | Premier appel de l'API jusqu'à ~90 s après une période sans visite (échelle zéro) |
| Traçabilité MLflow | L'entraînement Azure n'envoie **pas encore** ses exécutions à MLflow (DagsHub) : seul GitHub le fait |
| Opérations manuelles | Déploiement depuis Cloud Shell, sans persistance ; preuves console à faire à la main |
| Double chaîne | Les deux chaînes collectent et chargent Neon en parallèle : 2 fois plus de requêtes aux sources et de calcul Neon |

## 4. Conclusion et recommandation (à valider)

Les mesures justifient Azure pour **l'exécution planifiée** : régularité de 100 % contre 29 %, aucune
perte de données, droits séparés par tâche, image figée par commit. GitHub Actions reste le meilleur
outil pour ce qu'il fait bien : **tests, construction et déploiement** (CI/CD), déclenchés par un
changement de code et non par l'horloge.

Répartition recommandée :

| Rôle | Plateforme |
| --- | --- |
| Tests, prévol, construction et test de l'image, déploiement | GitHub Actions |
| Collecte, transformation, entraînement, optimisation, API | Azure Container Apps |
| Secours si Azure est indisponible ou le crédit épuisé | workflows GitHub gardés en déclenchement **manuel** |

Avant d'arrêter la planification côté GitHub, deux conditions :
1. brancher l'entraînement Azure sur MLflow, pour ne pas perdre le suivi des expériences ;
2. décider avec Jérémie de la source de vérité des données : branches Git ou conteneurs Blob.
