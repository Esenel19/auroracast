# Garde-fous du script de déploiement (retour TP3, § 9)

Demande de Jérémie : vérifier avant toute création l'abonnement, le groupe, la région autorisée, le
crédit, la limite de dépense, les droits et les garde-fous financiers ; créer le budget et vérifier
son destinataire avant les ressources de calcul ; **DRY_RUN=0 ne doit pas suffire à autoriser un
déploiement**.

## Nouvel enchaînement de `azure/deploiement_azure.sh`

| Ordre | Étape | Écrit dans Azure ? |
| --- | --- | --- |
| 0 | Lecture de l'abonnement (`az account show`, `az rest` : offre et limite de dépense), des politiques, de vos rôles, du groupe ; relevés saisis (abonnement attendu, crédit restant, fin du crédit) ; prévol local ; compilation des 2 modèles Bicep | non |
| 1 | **Décision 1** (`garde_fous.py`, G1 à G8) : NO-GO = arrêt, rien n'est créé. En simulation, le script s'arrête ici après avoir enregistré la décision | non |
| 2 | Confirmation liée à l'abonnement : taper `OUI` suivi des 4 derniers caractères de l'identifiant | non |
| 3 | Groupe de ressources, puis **garde-fous financiers** (`gardefous.bicep`) : groupe d'action (destinataire des alertes) et tentative de budget | oui (aucun calcul) |
| 4 | Lecture du destinataire réellement enregistré dans Azure ; **décision 2** (G1 à G9) : NO-GO = arrêt avant toute ressource de calcul | non |
| 5 | Ressources de calcul et de stockage (`main.bicep`) | oui |

Les décisions sont enregistrées ici : `decision_<horodatage>_1_avant_garde_fous.json` et
`decision_<horodatage>_2_avant_calcul.json`, à télécharger depuis Cloud Shell après chaque passage.

## Les 9 garde-fous (`azure/garde_fous.py`)

| | Vérifie | Source | Pourquoi |
| --- | --- | --- | --- |
| G1 | abonnement actif **et** égal à celui attendu | `az account show` + identifiant saisi | ne pas déployer dans un autre abonnement sélectionné par erreur |
| G2 | offre Azure for Students | `quotaId` de l'abonnement | les règles de coût du plan ne valent que pour cette offre |
| G3 | limite de dépense active | `spendingLimit = On` | c'est la vraie protection : crédit épuisé = abonnement désactivé, sans facturation |
| G4 | région autorisée | paramètres des politiques affectées (intersection si plusieurs) | éviter un refus en cours de déploiement |
| G5 | droits : créer (Owner ou Contributor) **et** attribuer les rôles (Owner, User Access Administrator ou RBAC Administrator) | `az role assignment list` | le modèle attribue des rôles aux identités |
| G6 | groupe absent ou étiqueté `projet=auroracast` | `az group show` | ne jamais écrire dans le groupe d'un autre projet |
| G7 | crédit relevé ≥ 10 $, crédit non expiré, fin prévue avant la fin du crédit | relevés du portail (P2) | le crédit n'est pas lisible par l'API pour cette offre : le relevé est donc saisi et tracé |
| G8 | prévol local au vert | `preflight_tp3.py` | les 16 contrôles du dépôt, du plan et des modèles |
| G9 | destinataire des alertes enregistré dans Azure = celui saisi ; budget créé **ou** refus de l'offre constaté | `az monitor action-group show`, résultat du déploiement du budget | les garde-fous financiers existent avant de consommer du crédit |

## Simulation réelle du 08/12/2026 (Azure Cloud Shell, rien n'est créé)

| Garde-fou | Résultat |
| --- | --- |
| G1 abonnement actif et attendu | ok |
| G2 offre Azure for Students | ok |
| G3 limite de dépense active | ok |
| G4 région autorisée | ok |
| G5 droits suffisants | ok |
| G6 groupe absent ou celui du projet | ok |
| G7 crédit relevé et dates | ok |
| G8 prévol local | ok |
| G9 garde-fous financiers | échec attendu : pas encore déployés à ce stade, ne bloque que la phase de calcul |
| **Décision 1** | **GO** |

Les commandes réelles d'Azure (offre, limite de dépense, politiques, rôles) répondent donc dans le
format attendu par `garde_fous.py`.

## Ce que ça ne garantit pas

- Le crédit restant reste un **relevé manuel** : l'API ne l'expose pas pour Azure for Students.
  Une erreur de saisie fausserait G7. Le relevé et sa date sont donc conservés dans la décision.
- Un budget ne bloque aucune dépense. Si l'offre accepte un jour les budgets, il alerte seulement ;
  l'arrêt réel vient de la limite de dépense (G3).
- Les tests (`tests/test_garde_fous.py`, 25 cas) prouvent la **logique de décision** sur des réponses
  d'Azure simulées. Le déroulé réel se vérifie en lançant la simulation dans Cloud Shell.

## Tests (`tests/test_garde_fous.py`)

- Un contexte complet donne GO.
- 17 contextes dégradés donnent chacun NO-GO, avec le bon garde-fou comme bloquant :
  - G1 : abonnement désactivé, autre abonnement, abonnement attendu non saisi ;
  - G2 : autre offre ;
  - G3 : limite de dépense désactivée ;
  - G4 : région interdite ;
  - G5 : Contributor seul, Reader ;
  - G6 : groupe d'un autre projet ;
  - G7 : crédit faible, non relevé, expiré, fin prévue après le crédit ;
  - G8 : prévol en échec ;
  - G9 : mauvais destinataire, budget en échec, garde-fous absents.
- Un budget créé et un refus de l'offre sont tous deux acceptés.
- La première décision n'attend pas G9, qui ne bloque que la phase de calcul.
- C13 vérifie l'ordre réel du script, et détecte une création placée avant la décision ou l'arrêt
  NO-GO retiré.
