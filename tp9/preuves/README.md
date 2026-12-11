# Étape 19 : lecture de la production (Cloud Shell, 11/12/2026 vers 13:48 UTC)

`bash tp9/lire_production.sh` ; lecture seule (GET et `az … show / list`), aucune ressource modifiée.
Archive `preuves_tp9.tar.gz`, SHA-256 `202bc7e858cc1556a2b8b817f40f67b600295d80cb811e73319489204581ee90`,
identique avant et après le téléchargement.

## Ce qui est vérifié

| Point | Constat |
| --- | --- |
| Image en service | `auroracast:d85f27c…` : le dernier commit (étape 19), déployé par la CI |
| États de fraîcheur (étape 18) | en ligne : `/api/health` donne `statut: ok`, 3 × `DATA_OK`, `modeles_illisibles: {}` ; `/api/previsions` sert la probabilité, le seuil, la classe, la version, la fraîcheur et les avertissements |
| Fraîcheur réelle | dernière tranche émise à 12:00 UTC, lue à 13:48 : âge de 1,8 h (moins de 4 h) |
| Avertissement réel | « `f107` absent » aux 3 horizons : la collecte GFZ n'est toujours pas planifiée (étape 5) |
| Tâches planifiées | collecte (toutes les 3 h), transform, ghcnh, train (quotidiennes) et tune (hebdomadaire) : 3 dernières exécutions `Succeeded` pour chacune |

## Ce qui n'est pas encore en ligne : les modèles de l'étape 17

Les modèles servis ont été entraînés le **11/12 à 10:13 UTC**, par la tâche Azure `caj-auroracast-train`.
La nouvelle configuration a été poussée **après** (commit 21bdc63). Les modèles en service suivent donc
encore l'**ancien** réglage :

| Horizon | En service (entraînement de 10:13) | Décision de l'étape 17 (config.json actuel) |
| --- | --- | --- |
| 6 h | régression logistique, seuil 0,25 (recalculé sur 2022-2023) | forêt, seuil figé 0,31 |
| 24 h | forêt, seuil 0,28 (recalculé) | forêt, seuil figé 0,26 |
| 48 h | forêt, seuil 0,24 (recalculé) | forêt, seuil figé 0,30 |

L'image d85f27c contient déjà le nouveau `config.json`. Le prochain entraînement planifié
(12/12 à 10:13 UTC) mettra donc en service la forêt à 6 h et les seuils figés. **À vérifier en
relançant `bash tp9/lire_production.sh` après cette heure** : `algorithme` doit valoir
`foret_aleatoire` aux 3 horizons, avec des seuils de 0,31, 0,26 et 0,30.

Ce décalage illustre l'intérêt de la `version` servie par horizon (étape 18) : elle montre quel
modèle répond réellement, indépendamment du code déployé.
